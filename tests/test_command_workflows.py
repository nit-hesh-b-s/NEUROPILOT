"""Realistic command and transfer regressions; no model training or external downloads."""
import copy
import hashlib
import io
import sys
import zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pytest
from neuropilot.agent.planner import make_plan,ClarificationNeeded,UnsupportedInstruction,validate_plan
from neuropilot.agent.downloads import verify_zip
from neuropilot.agent.executor import AgentExecutor

REQUEST='go to the kaggle website and try finding datasets related to convolutional neural networks and then download 3 datasets'


def raw(intent='OUT_OF_SCOPE',accepted=False):
    return {'intent':intent,'accepted':accepted,'confidence':0.999,'slots':[],'reason':'Unsupported intent' if not accepted else None}


def test_reported_request_is_planned_without_fabricating_neural_output():
    prediction=raw();before=copy.deepcopy(prediction)
    plan=make_plan(REQUEST,prediction)
    assert prediction==before
    assert plan['interpretation']['source']=='explicit_browser_grammar'
    assert [s['action'] for s in plan['steps']]==['navigate','dataset_search','request_datasets']
    assert plan['steps'][1]['query']=='convolutional neural networks'
    assert plan['steps'][2]['count']==3
    validate_plan(plan)


@pytest.mark.parametrize('command,expected',[
    ('Go to Kaggle','https://www.kaggle.com/datasets'),
    ('Open the kaggle website','https://www.kaggle.com/datasets'),
    ('Please visit www.kaggle.com','https://www.kaggle.com/datasets'),
    ('Open Wikipedia','https://en.wikipedia.org/wiki/Special:Search'),
    ('Navigate to https://example.com/path','https://example.com/path')])
def test_navigation_aliases_do_not_create_invalid_hosts(command,expected):
    assert make_plan(command,raw())['steps'][0]['url']==expected


@pytest.mark.parametrize('command',[
 'Go to Kaggle and find datasets about convolutional neural networks then download three datasets',
 'Open Kaggle and search for datasets related to convolutional neural networks and download 3 datasets',
 'Find datasets about convolutional neural networks on Kaggle and then download 3 datasets'])
def test_dataset_workflow_variants(command):
    plan=make_plan(command,raw())
    assert plan['steps'][-1]=={'action':'request_datasets','count':3}
    assert next(s for s in plan['steps'] if s['action']=='dataset_search')['query']=='convolutional neural networks'


@pytest.mark.parametrize('command',[
 'Open Kaggle and then delete all files',
 'Find datasets about cats and then upload them',
 'Search for cats and then email them to me',
 'Open https://example.com and then execute code'])
def test_entire_request_refused_before_any_action_when_unsafe_clause_present(command):
    with pytest.raises((UnsupportedInstruction,ClarificationNeeded)):
        make_plan(command,raw())


@pytest.mark.parametrize('count',[0,6,20])
def test_dataset_counts_are_bounded(count):
    with pytest.raises(ClarificationNeeded):
        make_plan('Find datasets about cats and download '+str(count)+' datasets',raw())


def test_ambiguous_site_is_actionable_clarification():
    with pytest.raises(ClarificationNeeded,match='full website URL'):
        make_plan('Go to the other website',raw())


def test_local_multi_step_uses_current_site_instead_of_forcing_arxiv():
    plan=make_plan('Search for attention is all you need, open the top result, and download the PDF',raw(),'http://127.0.0.1:8766/')
    assert [s['action'] for s in plan['steps']]==['search','open_result','download']


def test_zip_structure_crc_and_hash_are_actual(tmp_path):
    p=tmp_path/'data.zip'
    with zipfile.ZipFile(p,'w') as z:z.writestr('sample.csv','item,value\none,1\n')
    result=verify_zip(p)
    assert result['valid_zip'] and result['crc_checked'] and not result['extracted']
    assert result['sha256']==hashlib.sha256(p.read_bytes()).hexdigest()
    p.write_text('not a ZIP')
    with pytest.raises(ValueError,match='valid ZIP'):verify_zip(p)


def test_unapproved_zip_does_not_make_a_network_request(monkeypatch):
    def forbidden(*a,**k):pytest.fail('Unapproved transfer')
    monkeypatch.setattr('urllib.request.urlopen',forbidden)
    agent=AgentExecutor(None)
    result=agent._download(None,{'url':'https://example.invalid/data.zip','folder':str(agent.folder),'kind':'zip'},None)
    assert result['status']=='confirmation_required'


def test_neural_source_is_identified_when_accepted_intent_matches():
    plan=make_plan('Search for graph algorithms',raw('SEARCH',True),'http://127.0.0.1:8766/')
    assert plan['interpretation']['source']=='neural_with_explicit_arguments'
