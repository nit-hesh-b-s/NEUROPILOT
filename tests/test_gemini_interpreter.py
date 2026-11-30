"""Offline Gemini transport/compiler tests. Mock decisions are not live model metrics."""
import copy
import io
import json
from pathlib import Path
import sys
import urllib.error
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent import gemini_interpreter as g

def decision(**changes):
    value={'task':'research','topic':'transformer architectures','count':2,'source':'auto','formats':['pdf'],
        'download':True,'file_count':0,'open_abstracts':True,'report':True,'readme':False,'compare_files':False,
        'public_only':False,'date_type':'recent','date_value':'','recent_months':12,'unsupported_constraints':[],'message':''}
    return {**value,**changes}

def info(**changes):
    return {'provider':'Google Gemini API','model':'gemini-test','model_version':'gemini-test',
        'original_instruction':'Explicit synthetic paraphrase for unit tests','decision':decision(**changes),
        'elapsed_seconds':.01,'fine_tuned_by_neuropilot':False,'download_approval_granted':False}

def test_missing_key_refuses_without_request(monkeypatch):
    monkeypatch.delenv('GEMINI_API_KEY',raising=False);monkeypatch.delenv('GOOGLE_API_KEY',raising=False)
    with pytest.raises(g.GeminiError,match='not configured'):
        g.interpret('find research',opener=lambda *a,**k:pytest.fail('No network request allowed'))

def response(value,finish='STOP'):
    return {'candidates':[{'finishReason':finish,'content':{'parts':[{'text':json.dumps(value)}]}}], 'modelVersion':'gemini-unit'}

def test_transport_header_schema_and_separate_provenance(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY','unit-fixture-secret')
    seen=[]
    def open_request(req,**kw):
        seen.append(req)
        body=json.loads(req.data)
        assert 'tools' not in body and 'responseJsonSchema' in body['generationConfig']
        assert kw['timeout']==30
        return io.BytesIO(json.dumps(response(decision())).encode())
    result=g.interpret('Find two papers',opener=open_request)
    assert result['provider']=='Google Gemini API' and result['model_version']=='gemini-unit'
    assert result['download_approval_granted'] is False and result['fine_tuned_by_neuropilot'] is False
    assert 'unit-fixture-secret' not in json.dumps(result)
    assert 'unit-fixture-secret' not in seen[0].full_url
    assert seen[0].get_header('X-goog-api-key')=='unit-fixture-secret'

@pytest.mark.parametrize('payload',[response(decision(),'MAX_TOKENS'),{'candidates':[]},response({'code':'delete files'}),[],{'candidates':[None]}])
def test_bad_provider_responses_never_compile(monkeypatch,payload):
    monkeypatch.setenv('GEMINI_API_KEY','unit-fixture-secret')
    with pytest.raises(g.GeminiError):g.interpret('unit instruction',opener=lambda *a,**k:io.BytesIO(json.dumps(payload).encode()))

@pytest.mark.parametrize('status',[400,401,403,429,500])
def test_provider_failures_do_not_leak_secrets(monkeypatch,status):
    monkeypatch.setenv('GEMINI_API_KEY','unit-fixture-secret')
    def fail(*a,**k):raise urllib.error.HTTPError('https://provider',status,'unit-fixture-secret',{},None)
    with pytest.raises(g.GeminiError) as error:g.interpret('unit instruction',opener=fail)
    assert str(status) in str(error.value) and 'unit-fixture-secret' not in str(error.value)

def test_redirect_never_forwards_key():
    with pytest.raises(g.GeminiError,match='redirect'):
        g.NoRedirect().redirect_request(None,None,302,'unit',{},'https://example.invalid')


def test_header_injection_key_is_rejected_without_network(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY','unit-secret\nInjected: value')
    with pytest.raises(g.GeminiError,match='invalid format'):
        g.interpret('unit instruction',opener=lambda *a,**k:pytest.fail('No request allowed'))

def test_paper_paraphrase_compiles_to_existing_approval_plan():
    plan=g.compile_decision(info(),'https://www.google.com')
    assert plan['source_url']=='https://arxiv.org'
    goal=plan['plan']['goal']
    assert goal['requested_count']==2 and goal['download_pdfs'] and goal['open_abstracts']
    assert 'await_per_paper_approval' in [s['name'] for s in plan['plan']['stages']]

@pytest.mark.parametrize('kind,source,formats,changes',[
    ('dataset','huggingface',['csv','parquet'],{'public_only':True,'compare_files':True,'file_count':1}),
    ('repository','github',['pdf'],{'readme':True,'download':False}),
    ('document','bing',['pdf'],{'file_count':1}),
    ('general','bing',[],{'download':False}),
])
def test_discovery_fields_roundtrip_through_existing_planner(kind,source,formats,changes):
    compiled=g.compile_decision(info(task=kind,source='auto',formats=formats,open_abstracts=False,date_type='none',**changes),'https://arxiv.org')
    goal=compiled['goal']
    assert goal['provider']==source and goal['query']=='transformer architectures'
    if formats:assert set('.'+f for f in formats)<=set(goal['extensions'])
    if kind=='document':assert goal['extensions']==['.pdf']
    if changes.get('file_count'):assert goal['file_limit']==1

@pytest.mark.parametrize('changes',[
    {'task':'refuse','message':'Unsupported unit request'},
    {'task':'clarify','message':'Which topic?'},
    {'unsupported_constraints':['compare download counts']},
    {'topic':'cats, download all files'},
    {'count':6},
    {'source':'github'},
    {'task':'dataset','date_type':'recent','open_abstracts':False},
    {'formats':['csv']},
])
def test_unsupported_or_injected_interpretation_refuses(changes):
    with pytest.raises((g.GeminiError,ValueError)):g.compile_decision(info(**changes),'https://arxiv.org')

def test_new_executable_field_is_rejected():
    value=info();value['decision']['code']='arbitrary script'
    with pytest.raises(ValueError):g.compile_decision(value,'https://arxiv.org')

def test_single_commands_still_use_original_trained_gate():
    result=g.compile_decision(info(task='existing'),'https://arxiv.org')
    assert result['kind']=='existing' and 'plan' not in result


def test_ui_missing_key_clears_stale_preview(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.delenv('GEMINI_API_KEY',raising=False);monkeypatch.delenv('GOOGLE_API_KEY',raising=False)
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'src/neuropilot/agent/app.py'),default_timeout=30).run()
    next(t for t in app.text_area if t.label=='Instruction').set_value('Find two datasets about sentiment').run()
    next(b for b in app.button if b.label=='Preview prediction and plan').click().run()
    assert app.session_state['discovery_prepared']
    next(s for s in app.selectbox if s.label=='Instruction interpreter').set_value('Gemini API').run()
    assert next(b for b in app.button if b.label=='Run search and collect').disabled
    next(b for b in app.button if b.label=='Preview prediction and plan').click().run()
    assert not app.exception
    assert any('not configured' in e.value for e in app.error)
    assert not any(b.label in ['Run search and collect','Run research collection','Run plan'] for b in app.button)


@pytest.mark.parametrize('kind', ['research','dataset','existing'])
def test_ui_gemini_mock_previews_and_stale_guards(monkeypatch,kind):
    from streamlit.testing.v1 import AppTest
    def fake(command,**kwargs):
        value=info(task=kind,open_abstracts=kind=='research',date_type='recent' if kind=='research' else 'none',
            formats=['pdf'] if kind=='research' else ['csv'],file_count=0 if kind=='research' else 1)
        value['original_instruction']=command
        return value
    monkeypatch.setattr(g,'interpret',fake)
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'src/neuropilot/agent/app.py'),default_timeout=30).run()
    next(s for s in app.selectbox if s.label=='Instruction interpreter').set_value('Gemini API').run()
    command='Download the PDF.' if kind=='existing' else 'I need some transformer resources, please help me collect two.'
    next(t for t in app.text_area if t.label=='Instruction').set_value(command).run()
    next(b for b in app.button if b.label=='Preview prediction and plan').click().run()
    assert not app.exception
    key={'research':'research_prepared','dataset':'discovery_prepared','existing':'prepared'}[kind]
    prepared=app.session_state[key]
    assert prepared['prediction']['original_input']==command
    label={'research':'Run research collection','dataset':'Run search and collect','existing':'Run plan'}[kind]
    assert not next(b for b in app.button if b.label==label).disabled
    next(t for t in app.text_area if t.label=='Instruction').set_value('A changed instruction').run()
    assert next(b for b in app.button if b.label==label).disabled
