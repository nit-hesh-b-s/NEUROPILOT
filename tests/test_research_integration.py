"""Real CPU models and loopback-only PDFs. Requires the existing local fixture server."""
from datetime import date
import csv
import io
import json
from pathlib import Path
import sys
import urllib.request
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.goal_parser import parse_goal,EXAMPLE
from neuropilot.agent.research_planner import make_research_plan
from neuropilot.agent.research_runner import start_collection,decide_pdf,load_state
from neuropilot.agent.research_report import csv_bytes
from neuropilot.agent.nlu import NLU
from neuropilot.agent.planner import make_plan,ClarificationNeeded
from neuropilot.agent.executor import AgentExecutor,verify_pdf


@pytest.fixture(scope='module')
def nlu():
    with urllib.request.urlopen('http://127.0.0.1:8766/research/api',timeout=3) as r:
        assert b'FICTIONAL LOCAL TEST DATA' in r.read()
    return NLU()


def run(command,nlu):
    plan=make_research_plan(command,parse_goal(command)['goal'])
    return start_collection(plan,nlu,fixture=True,channel='chromium')


def decision(s,index,approve,nlu=None,**changes):
    p=s['papers'][index];pending=p['pending']
    return decide_pdf(s['state_path'],p['arxiv_id'],changes.get('url',pending['url']),
        changes.get('folder',pending['folder']),approve,user_confirmed=changes.get('confirmed',approve),nlu=nlu)


def test_compound_cannot_be_single_download(nlu):
    raw=nlu.predict(EXAMPLE)
    with pytest.raises(ClarificationNeeded,match='research collection'):make_plan(EXAMPLE,raw)


def test_actual_collection_approval_cancellation_export_and_duplicates(nlu):
    s=run(EXAMPLE,nlu)
    assert s['status']=='AWAITING_APPROVAL' and len(s['papers'])==3,s
    assert s['summary']['abstracts_verified']==3
    assert not list((Path(s['papers'][0]['pending']['folder'])).glob('*.pdf'))
    with pytest.raises(ValueError,match='differs'):decision(s,0,True,nlu,url='http://127.0.0.1:8766/other.pdf')
    with pytest.raises(ValueError,match='differs'):decision(s,0,True,nlu,folder=str(Path(s['papers'][0]['pending']['folder']).parent))
    with pytest.raises(ValueError,match='confirmation'):decision(s,0,True,nlu,confirmed=False)
    s=decision(s,0,True,nlu)
    assert s['papers'][0]['download_status']=='verified'
    assert verify_pdf(s['papers'][0]['file_path'])['valid_pdf']
    old=load_state(s['state_path'])
    with pytest.raises(ValueError,match='duplicate'):decide_pdf(s['state_path'],s['papers'][0]['arxiv_id'],s['papers'][0]['pdf_url'],'unused',True,True,nlu)
    s=decision(s,1,False)
    assert s['papers'][1]['download_status']=='cancelled'
    s=decision(s,2,True,nlu)
    assert s['status']=='PARTIAL_SUCCESS' and s['summary']['downloaded_verified']==2
    assert len(list(Path(s['papers'][2]['file_path']).parent.glob('*.pdf')))==2
    rows=list(csv.DictReader(io.StringIO(csv_bytes(s).decode('utf-8-sig'))))
    assert [r['title'] for r in rows]==[p['title'] for p in s['papers']]
    assert [r['download_status'] for r in rows]==['verified','cancelled','verified']
    assert all(p['abstract_verification']['raw_bilstm']['intent']=='OPEN_WEBSITE' for p in s['papers'])


def test_missing_corrupt_pdf_and_no_filler(nlu):
    s=run('Find 5 research papers about CNN-based image classification published recently, download their PDFs, generate a collection report.',nlu)
    assert len(s['papers'])==5 and s['papers'][3]['download_status']=='unavailable'
    s=decision(s,4,True,nlu)
    assert s['papers'][4]['download_status']=='failed'
    assert 'not a PDF' in s['papers'][4]['error']
    s=run('Find 5 research papers about quantum chemistry published recently',nlu)
    assert len(s['papers'])==1 and s['status']=='PARTIAL_SUCCESS' and s.get('shortfall')


def test_mismatched_and_delayed_abstracts(nlu):
    s=run('Find one research paper about ambiguous, open their abstracts',nlu)
    assert s['papers'][0]['abstract_verification']['status']=='failed' and s['status']=='PARTIAL_SUCCESS'
    s=run('Find one research paper about delayed, open their abstracts',nlu)
    assert s['papers'][0]['abstract_verification']['status']=='verified'


def test_actual_nlu_simple_still_runs(nlu):
    raw=nlu.predict('Scroll down 500 pixels.')
    assert raw['intent']=='SCROLL' and raw['accepted']
    assert make_plan('Scroll down 500 pixels.',raw)['steps'][0]['amount']==500


def test_actual_browser_ignores_category_heading_before_paper_title(nlu,tmp_path,monkeypatch):
    # Explicit controlled HTML reproduces arXiv's category h1 before the paper h1.
    from neuropilot.agent.research_sources.fixture_data import records
    r=records()[0]
    paper={'arxiv_id':r['id'],'title':r['title'],'abstract_url':r['abstract_url']}
    agent=AgentExecutor(nlu,browser_channel='chromium')
    launch=agent._launch_browser
    class WrappedBrowser:
        def __init__(self,b):self.b=b;self.version=b.version
        def new_context(self,**kw):
            context=self.b.new_context(**kw)
            context.route('**/research/abs/*',lambda route:route.fulfill(
                body='<meta name="citation_arxiv_id" content="'+r['id']+'"><h1>Computer Science category</h1><h1>'+r['title']+'</h1><blockquote>A clearly labelled controlled test abstract, not a live paper.</blockquote>',
                content_type='text/html'))
            return context
        def close(self):self.b.close()
    monkeypatch.setattr(agent,'_launch_browser',lambda p:WrappedBrowser(launch(p)))
    result=agent.verify_research_abstract(paper,tmp_path)
    assert result['status']=='verified',result
