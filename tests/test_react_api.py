"""Transport guards with explicit unit fixtures; these are not live model metrics."""
import hashlib
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from neuropilot.agent import react_api as api


@pytest.fixture
def client():
    api.SESSIONS.clear()
    with TestClient(api.app) as client:
        client.get('/api/session')
        yield client
    api.SESSIONS.clear()


def stored(client):
    return api.SESSIONS[client.cookies['np_session']]


def post(client, path, body):
    return client.post('/api/' + path, json=body, headers={'X-NP-Token':stored(client)['token']})


def test_session_identity_matches_existing_browser_contract(client):
    s=stored(client)
    assert len(s['id']) == 32 and int(s['id'],16)
    assert client.get('/api/state').json()['rows'] == []
    assert 'HttpOnly' in client.get('/api/session').headers['set-cookie']


def test_csrf_host_and_foreign_origin_rejected(client):
    assert client.post('/api/run',json={'command':'x'}).status_code == 403
    assert client.get('/api/state',headers={'Host':'evil.invalid'}).status_code == 403
    assert client.get('/api/state',headers={'Origin':'https://evil.invalid'}).status_code == 403
    assert client.get('/api/state',headers={'Origin':'http://127.0.0.1:5173'}).status_code == 200


def test_blank_duplicate_stale_and_url_injection_rejected(client):
    assert post(client,'run',{'command':'  '}).status_code == 422
    assert post(client,'run',{'command':'x','url':'https://evil.invalid'}).status_code == 422
    assert post(client,'run',{'command':'x','revision':99}).status_code == 409
    stored(client)['busy']=True
    assert post(client,'run',{'command':'x'}).status_code == 409


def test_sessions_do_not_share_results_or_files(client):
    stored(client)['result']={'status':'FAILED','reason':'Private unit fixture'}
    with TestClient(api.app) as other:
        assert other.get('/api/state').status_code == 401
        state=other.get('/api/session').json()
        assert state['result'] == {} and state['token'] != stored(client)['token']
        assert other.get('/api/files/missing').status_code == 404


def test_restore_validates_id_and_missing_collection(client):
    assert post(client,'restore',{'collection_id':'../outside'}).status_code == 422
    assert post(client,'restore',{'collection_id':'0'*32}).status_code == 404
    assert stored(client)['result'] == {}


def test_restore_uses_recorded_state_without_worker(client,monkeypatch):
    monkeypatch.setattr(api,'load',lambda path:{'children':[],'status':'SUCCESS'})
    monkeypatch.setattr(api,'refresh',lambda s:s)
    monkeypatch.setattr(api.core,'worker',lambda *a:pytest.fail('Restore must not execute'))
    r=post(client,'restore',{'collection_id':'a'*32})
    assert r.status_code == 200 and r.json()['revision'] == 1
    assert r.json()['events'][0]['event'] == 'loaded_recorded_collection_no_new_execution'


def test_approval_rejects_unknown_id_and_client_target_override(client):
    stored(client)['result']={'pending_download':{'url':'https://example.invalid/unit.pdf','destination':'unit-only.pdf'}}
    assert client.get('/api/state').json()['fileRows'][0][4] == 'https://example.invalid/unit.pdf'
    assert 'files' not in stored(client)['result']
    assert post(client,'decision',{'ids':['changed'],'approved':True}).status_code == 409
    assert post(client,'decision',{'ids':['current_pdf'],'approved':True,'destination':'changed'}).status_code == 422
    assert post(client,'decision',{'ids':['current_pdf'],'approved':True,'revision':1}).status_code == 409


def test_reject_pdf_never_executes_download(client,monkeypatch):
    s=stored(client);s['result']={'pending_download':{'url':'https://example.invalid/unit.pdf','destination':'unit-only.pdf'}}
    monkeypatch.setattr(api.core,'worker',lambda *a:pytest.fail('Rejection must not download'))
    assert post(client,'decision',{'ids':['current_pdf'],'approved':False}).status_code == 202
    assert not s['result']['pending_download'] and s['result']['files'][0]['download_status'] == 'cancelled'
    assert s['result']['files'][0]['url'] == 'https://example.invalid/unit.pdf'
    assert post(client,'decision',{'ids':['current_pdf'],'approved':True,'revision':s['revision']}).status_code == 409


def test_worker_uses_existing_prepare_payload_and_preserves_provenance(client,monkeypatch):
    s=stored(client)
    monkeypatch.setattr(api.core,'prepare',lambda c,p:{'original_instruction':c,'raw_bilstm_original':{'explicit_unit_fixture':True}})
    monkeypatch.setattr(api.core,'payload',lambda p:{'command':p['original_instruction']})
    monkeypatch.setattr(api.core,'worker',lambda req,session:iter([({'event':'unit_recorded_event'},{'status':'SUCCESS','final_url':'https://example.invalid/unit'})]))
    api.execute(s,command='Unit fixture only')
    assert s['result']['browser_context']['history'] == ['https://example.invalid/unit']
    assert s['prepared']['raw_bilstm_original']['explicit_unit_fixture'] is True
    assert s['events'][-1]['event'] == 'unit_recorded_event' and not s['busy']


def test_failed_new_command_clears_stale_success(client,monkeypatch):
    s=stored(client);s['result']={'status':'SUCCESS','results':[{'title':'Old unit result'}]}
    def fail(*args):raise ValueError('Explicit unit failure')
    monkeypatch.setattr(api.core,'prepare',fail)
    api.execute(s,command='Unit failure')
    assert s['result']['status'] == 'FAILED' and 'results' not in s['result']
    assert s['result']['error'] == 'Explicit unit failure' and not s['busy']


def test_cancel_during_interpretation_prevents_worker(client,monkeypatch):
    s=stored(client)
    def prepare(*args):s['cancel']=True;return {}
    monkeypatch.setattr(api.core,'prepare',prepare)
    monkeypatch.setattr(api.core,'worker',lambda *a:pytest.fail('Cancelled interpretation must not execute'))
    api.execute(s,command='Unit cancellation')
    assert s['result']['status'] == 'FAILED' and 'Stopped' in s['result']['error']


def test_stop_only_targets_current_session(client,monkeypatch):
    calls=[]
    monkeypatch.setattr(api.core,'stop',lambda ident:calls.append(ident) or 'Stop requested')
    assert post(client,'stop',{}).status_code == 200
    assert calls == [stored(client)['id']] and stored(client)['cancel'] is True


def test_file_export_stable_isolated_and_hash_checked(client,tmp_path,monkeypatch):
    from neuropilot.agent import executor
    monkeypatch.setattr(executor,'APPROVED_DOWNLOAD_ROOT',tmp_path)
    source=tmp_path/'unit.csv';source.write_bytes(b'Explicit unit data\n')
    stored(client)['result']={'status':'SUCCESS','files':[{'file_path':str(source),'approval_status':'approved',
        'download_status':'verified','verification':{'sha256':hashlib.sha256(source.read_bytes()).hexdigest()}}]}
    url=client.get('/api/state').json()['files'][0]['url']
    assert client.get('/api/state').json()['files'][0]['url'] == url
    assert client.get(url).content == source.read_bytes()
    with TestClient(api.app) as other:
        other.get('/api/session');assert other.get(url).status_code == 404
    source.write_bytes(b'Changed bytes')
    assert client.get(url).status_code == 404


def test_voice_invalid_bytes_produce_error_not_transcript(client):
    r=client.post('/api/transcribe',headers={'X-NP-Token':stored(client)['token']},files={'audio':('invalid.wav',b'not audio')})
    assert r.status_code == 422 and 'text' not in r.json()
