"""Explicit synthetic inputs; actual Chrome/CPU/loopback-file execution, not live Gemini metrics."""
import copy
import json
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent import gemini_interpreter as g,collection_workflow as w
from neuropilot.agent.nlu import NLU

def decision(**kw):
    return {'task':'research','topic':'CNN-based image classification','count':3,'source':'auto','formats':['pdf'],
        'download':True,'file_count':0,'open_abstracts':True,'report':True,'readme':False,'compare_files':False,
        'public_only':True,'date_type':'recent','date_value':'','recent_months':12,'unsupported_constraints':[],'message':'',**kw}

def compiled(**kw):
    info={'original_instruction':'Explicit synthetic fixture instruction','provider':'synthetic unit schema fixture','decision':decision(**kw)}
    return {**g.compile_decision(info,'https://www.bing.com'),'original_instruction':info['original_instruction']}

def test_preserves_distinct_find_and_select_quantities():
    p=compiled(count=5,selection_count=3)
    assert p['candidate_count']==5 and p['plan']['goal']['requested_count']==3
    p=compiled(task='repository',count=5,selection_count=3,topic='Python browser automation',formats=[],download=False,date_type='none',open_abstracts=False,readme=True,compare_files=True)
    assert p['candidate_count']==5 and p['goal']['result_limit']==3
    with pytest.raises(g.GeminiError):compiled(count=2,selection_count=3)


def test_explicit_legacy_doc_format_is_preserved():
    p=compiled(task='document',formats=['doc'],date_type='none',open_abstracts=False)
    assert p['goal']['extensions']==['.doc']


def test_human_readable_summary_accepts_discovery_text_steps_and_combined_plans():
    from neuropilot.agent.presentation import summary
    dataset=compiled(task='dataset',topic='sentiment analysis',formats=['csv'],date_type='none',open_abstracts=False)
    assert isinstance(dataset['plan']['steps'][0],str)
    text=summary({'status':'RUNNING'},dataset)
    assert 'sentiment analysis' in text and 'huggingface.co' in text
    combined={'kind':'combined','children':[compiled(),dataset]}
    text=summary({'status':'RUNNING'},combined)
    assert 'CNN-based image classification' in text and 'sentiment analysis' in text


def test_document_identification_does_not_invent_pdf_or_download_requirement():
    task=compiled(task='document',topic='asyncio',source='python_docs',formats=['pdf'],date_type='none',open_abstracts=False)
    task['interpretation']['original_instruction']='Find official Python asyncio documentation and identify downloadable documentation files.'
    effective,note=w.normalize_document_identification(task)
    assert note and '.zip' in effective['goal']['extensions'] and not effective['goal']['download_requested']
    assert 'identify' in effective['goal']['original_instruction']
    assert task['interpretation']['decision']['formats']==['pdf']
    task['interpretation']['original_instruction']='Find documentation and identify PDF files.'
    effective,_=w.normalize_document_identification(task)
    assert effective['goal']['extensions']==['.pdf']
    task['interpretation']['original_instruction']='Find documentation and download PDF files after approval.'
    assert w.normalize_document_identification(task)==(task,None)


def test_locate_downloadable_documentation_is_identification_only():
    task=compiled(task='document',topic='asyncio',source='python_docs',formats=['pdf'],date_type='none',open_abstracts=False)
    task['interpretation']['original_instruction']='Find official asyncio reference sections and locate downloadable documentation if available.'
    effective,note=w.normalize_document_identification(task)
    assert note and not effective['goal']['download_requested']
    assert '.zip' in effective['goal']['extensions']
    assert task['interpretation']['decision']['download'] is True

def test_mixed_requests_cannot_discard_either_resource_category():
    a=decision(count=2,download=False)
    b=decision(task='dataset',count=3,topic='image classification',date_type='none',open_abstracts=False,formats=['csv'],file_count=1)
    p=compiled(task='combined',subtasks=[a,b])
    assert [c['kind'] for c in p['children']]==['research','discovery']
    assert p['children'][1]['goal']['provider']=='huggingface'
    with pytest.raises(g.GeminiError):compiled(task='combined')
    with pytest.raises(g.GeminiError):compiled(subtasks=[a,b])

@pytest.fixture(scope='module')
def nlu():return NLU()

def test_actual_chrome_batch_three_files_once_and_replay(nlu):
    s=w.start(compiled(),nlu,fixture=True,channel='chrome')
    assert s['summary']['verified_results']==3 and s['status']=='AWAITING_APPROVAL',s
    targets=w.pending_targets(s)
    assert len(targets)==3 and all(t['url'].startswith('http://127.0.0.1:8766/') for t in targets)
    assert all(not Path(t['destination']).exists() for t in targets)
    changed=copy.deepcopy(targets);changed[-1]['destination']+='-changed'
    with pytest.raises(ValueError,match='changed'):w.batch_decide(s['state_path'],changed,True,True,nlu)
    assert all(not Path(t['destination']).exists() for t in targets)
    with pytest.raises(ValueError,match='approval'):w.batch_decide(s['state_path'],targets,True,False,nlu)
    s=w.batch_decide(s['state_path'],targets,True,True,nlu,confirmation_source='explicit synthetic loopback batch test approval')
    assert s['status']=='SUCCESS' and s['summary']['downloaded_verified']==3,s
    assert len(s['batch_decisions'])==1
    assert all(Path(t['destination']).is_file() for t in targets)
    sizes=[Path(t['destination']).stat().st_size for t in targets]
    s=w.batch_decide(s['state_path'],targets,True,True,nlu)
    assert len(s['batch_decisions'])==1 and sizes==[Path(t['destination']).stat().st_size for t in targets]
    assert s['reports']['csv'] and Path(s['reports']['csv']).is_file()

def test_actual_batch_rejection_and_missing_source_are_partial(nlu):
    s=w.start(compiled(count=1),nlu,fixture=True,channel='chrome')
    targets=w.pending_targets(s)
    s=w.batch_decide(s['state_path'],targets,False)
    assert s['status']=='PARTIAL_SUCCESS' and s['summary']['downloaded_verified']==0
    assert all(not Path(t['destination']).exists() for t in targets)
    s=w.start(compiled(topic='quantum chemistry',count=5,download=False,open_abstracts=False),nlu,fixture=True,channel='chrome')
    assert s['status']=='PARTIAL_SUCCESS' and s['summary']['selected']==1

def test_failed_child_does_not_hide_successful_child(monkeypatch):
    s={'children':[{'id':'0','kind':'research','status':'FAILED','error':'Explicit synthetic failure'}], 'running':False}
    assert w.refresh(s)['status']=='FAILED'


def test_interrupted_pdf_attempt_is_never_success():
    from neuropilot.agent.research_runner import refresh
    s={'goal':{'requested_count':1,'download_pdfs':True},'papers':[{'approval_status':'approved',
        'download_status':'attempting','abstract_verification':{'status':'verified'}}], 'plan':{'stages':[]}}
    assert refresh(s)['status']=='PARTIAL_SUCCESS'


def test_candidate_pool_shortfall_is_reported_even_if_selection_count_met():
    from neuropilot.agent.research_runner import refresh
    p={'approval_status':'not_requested','download_status':'not_requested','abstract_verification':{'status':'verified'}}
    s={'goal':{'requested_count':1,'download_pdfs':False},'papers':[p],'candidate_papers':[p],
       'candidate_count':3,'plan':{'stages':[]}}
    assert refresh(s)['status']=='PARTIAL_SUCCESS'

def test_session_storage_is_isolated_and_not_part_of_reports(monkeypatch):
    from neuropilot.agent.browser_session import state_path
    monkeypatch.setenv('NEUROPILOT_BROWSER_SESSION','a'*32)
    a=state_path()
    monkeypatch.setenv('NEUROPILOT_BROWSER_SESSION','b'*32)
    assert state_path()!=a and a.name=='storage.json'
    monkeypatch.setenv('NEUROPILOT_BROWSER_SESSION','../bad')
    with pytest.raises(ValueError):state_path()
