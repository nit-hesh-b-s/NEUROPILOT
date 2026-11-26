"""Actual CPU NLU, Chrome and explicit loopback-only test file approvals."""
import json,sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.discovery_parser import parse_discovery
from neuropilot.agent.discovery_runner import start,decide,finish,load
from neuropilot.agent.nlu import NLU


@pytest.fixture(scope='module')
def nlu():return NLU()


def test_real_search_multiple_formats_and_approval_replay(nlu):
    goal=parse_discovery('Find files related to CNN image classification and download the available files',
                         'http://127.0.0.1:8766/collect/index.html',inspect_pages=2)
    state=start(goal,nlu,channel='chromium')
    assert state['status']=='AWAITING_APPROVAL',state
    assert state['attempts'][0]['search_submitted'] is True
    assert state['summary']['pages_inspected']==2
    assert {'.csv','.zip','.docx','.pdf'}<={f['extension'] for f in state['files']}
    assert not list((Path(state['files'][0]['destination']).parent).glob('*'))
    f=state['files'][0]
    with pytest.raises(ValueError,match='changed'):
        decide(state['state_path'],f['id'],f['url']+'?changed',f['destination'],True,True)
    with pytest.raises(ValueError,match='confirmation'):
        decide(state['state_path'],f['id'],f['url'],f['destination'],True,False)
    for ext in ['.csv','.zip','.docx','.pdf']:
        f=next(f for f in state['files'] if f['extension']==ext)
        assert f['url'].startswith('http://127.0.0.1:8766/')
        state=decide(state['state_path'],f['id'],f['url'],f['destination'],True,True,
                     confirmation_source='explicit synthetic fixture test approval')
        actual=next(r for r in state['files'] if r['id']==f['id'])
        assert actual['download_status']=='verified' and Path(actual['file_path']).stat().st_size>0
        with pytest.raises(ValueError,match='duplicate'):
            decide(state['state_path'],f['id'],f['url'],f['destination'],True,True)
    pending=next(f for f in state['files'] if f['approval_status']=='available')
    state=decide(state['state_path'],pending['id'],pending['url'],pending['destination'],False)
    assert next(f for f in state['files'] if f['id']==pending['id'])['download_status']=='cancelled'
    assert state['summary']['verified_downloads']==4
    assert load(state['state_path'])['summary']==state['summary']


def test_finish_does_not_download_and_makes_no_approval(nlu):
    goal=parse_discovery('Find files about MCP server projects and download the available files',
                         'http://127.0.0.1:8766/collect/index.html',inspect_pages=1)
    state=start(goal,nlu,channel='chromium')
    target=Path(state['files'][0]['destination']).parent
    state=finish(state['state_path'])
    assert state['status']=='PARTIAL_SUCCESS'
    assert all(f['approval_status']=='not_selected' for f in state['files'])
    assert not target.exists()


def test_source_failure_returns_actual_error_and_empty_results(nlu,monkeypatch):
    from neuropilot.agent import discovery_runner as runner
    def fail(*a,**k):raise ValueError('Explicit injected source unavailable; not a live outage')
    monkeypatch.setattr(runner,'api_search',fail)
    goal=parse_discovery('Show the top 3 results about MCP server projects','https://github.com',allow_fallback=False)
    state=start(goal,nlu,channel='chromium')
    assert state['status']=='FAILED' and not state['results']
    assert 'injected source unavailable' in state['attempts'][0]['error']
