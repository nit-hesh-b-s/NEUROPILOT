"""Emergency repair regressions for existing commands and observable browser effects."""
import copy
import sys
import threading
import http.server
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pytest
from neuropilot.agent.planner import make_plan,UnsupportedInstruction
from neuropilot.agent.executor import AgentExecutor
from neuropilot.agent.trace import Trace


def pred(intent,slots=()):
    return {'intent':intent,'slots':list(slots),'accepted':True,'confidence':0.99}


def test_open_the_website_resolves_the_existing_starting_context():
    p=make_plan('Open the website.',pred('OPEN_WEBSITE',[{'type':'TARGET','text':'the website'}]),'http://127.0.0.1:8766/')
    assert p['steps']==[{'action':'navigate','url':'http://127.0.0.1:8766/'}]


def test_find_article_keeps_query_when_model_slots_are_missing():
    p=make_plan('Find a document about neural networks.',pred('FIND_DOCUMENT'),'http://127.0.0.1:8766/')
    assert p['steps'][-1]['query']=='neural networks'


def test_kaggle_name_is_not_an_invalid_single_label_hostname():
    p=make_plan('Go to Kaggle',pred('OPEN_WEBSITE',[{'type':'WEBSITE','text':'Kaggle'}]))
    assert p['steps'][0]['url']=='https://www.kaggle.com/datasets'


def test_unsupported_dataset_request_stays_rejected_with_actionable_reason():
    raw={'intent':'OUT_OF_SCOPE','accepted':False,'confidence':0.999,'slots':[],'reason':'Unsupported intent'}
    before=copy.deepcopy(raw)
    with pytest.raises(UnsupportedInstruction,match='short browser|PDF|dataset'):
        make_plan('go to kaggle and find datasets and download 3 datasets',raw)
    assert raw==before


def test_search_must_not_pass_just_because_query_was_already_in_body(tmp_path,monkeypatch):
    from playwright.sync_api import sync_playwright,TimeoutError as PlaywrightTimeout
    import os
    root=Path(__file__).resolve().parents[1]
    monkeypatch.setenv('PLAYWRIGHT_BROWSERS_PATH',str(root/'.tools/browsers'))
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page()
        page.set_content('<h1>Marketing mentions graph algorithms</h1><form onsubmit="event.preventDefault()"><input type="search" aria-label="Search"><button>Search</button></form>')
        agent=AgentExecutor(None,mode='dom');agent.http_status={}
        original=page.wait_for_function
        monkeypatch.setattr(page,'wait_for_function',lambda *a,**k:original(*a,**{**k,'timeout':500}))
        trace=Trace(tmp_path/'traces');trace.plan_id='controlled-noop';trace.intent='SEARCH'
        with pytest.raises(PlaywrightTimeout):
            agent._step(page,page.context,{'action':'search','query':'graph algorithms'},trace,1,None)
        browser.close()


def test_scroll_up_restores_the_previous_command_viewport(tmp_path,monkeypatch):
    from neuropilot.agent import executor
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            data=b'<html><body style="height:4000px">Controlled scroll fixture</body></html>'
            self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        def log_message(self,*a):pass
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    class StubNLU:
        def predict(self,text):
            return pred('SCROLL',[{'type':'DIRECTION','text':'down' if 'down' in text else 'up'},{'type':'AMOUNT','text':'500 pixels' if 'down' in text else '100 pixels'}])
    monkeypatch.setattr(executor,'Trace',lambda root:Trace(tmp_path/'traces'))
    try:
        agent=AgentExecutor(StubNLU())
        url='http://127.0.0.1:'+str(server.server_port)+'/'
        down=agent.run('Scroll down 500 pixels.',current_url=url)
        up=agent.run('Scroll up 100 pixels.',current_url=url,viewport_state=down.get('viewport_state'))
        assert down['step_results'][-1]['postcondition']['scroll'][1]==500
        post=up['step_results'][-1]['postcondition']
        assert post['before_scroll'][1]==500 and post['scroll'][1]==400
    finally:
        server.shutdown();server.server_close()


def test_find_does_not_report_unrelated_document_as_a_match(tmp_path,monkeypatch):
    from playwright.sync_api import sync_playwright
    from neuropilot.agent.planner import ClarificationNeeded
    root=Path(__file__).resolve().parents[1]
    monkeypatch.setenv('PLAYWRIGHT_BROWSERS_PATH',str(root/'.tools/browsers'))
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page()
        page.set_content("""<form onsubmit="event.preventDefault();document.querySelector('#result-heading').textContent=document.querySelector('input').value">
            <input type="search" aria-label="Search"><button>Search</button></form>
            <h2 id="result-heading">Featured</h2><article data-result><h2><a href="https://example.invalid/paper">Attention Is All You Need</a></h2></article>""")
        agent=AgentExecutor(None,mode='dom');agent.http_status={}
        trace=Trace(tmp_path/'traces');trace.plan_id='controlled-find';trace.intent='FIND_DOCUMENT'
        with pytest.raises(ClarificationNeeded,match='matching document'):
            agent._step(page,page.context,{'action':'search','query':'graph algorithms'},trace,1,None)
        browser.close()


def test_search_does_not_select_an_unrelated_login_field(monkeypatch):
    from playwright.sync_api import sync_playwright
    from neuropilot.agent.grounding import Grounder
    root=Path(__file__).resolve().parents[1]
    monkeypatch.setenv('PLAYWRIGHT_BROWSERS_PATH',str(root/'.tools/browsers'))
    with sync_playwright() as p:
        browser=p.chromium.launch();page=browser.new_page()
        page.set_content('<main><form><input type="text" name="username" aria-label="Username"><button>Sign in</button></form></main>')
        assert Grounder(mode='dom')._dom(page,'search','graph algorithms') is None
        browser.close()


def test_find_accepts_wikipedia_highlighted_exact_match(tmp_path,monkeypatch):
    from playwright.sync_api import sync_playwright
    from neuropilot.agent.grounding import Grounder
    root=Path(__file__).resolve().parents[1]
    monkeypatch.setenv('PLAYWRIGHT_BROWSERS_PATH',str(root/'.tools/browsers'))
    with sync_playwright() as p:
        browser=p.chromium.launch();page=browser.new_page()
        page.set_content("""<form onsubmit="event.preventDefault();document.querySelector('#result-heading').textContent=document.querySelector('input').value">
            <input type="search" aria-label="Search"><button>Search</button></form><h2 id="result-heading">Search results</h2>
            <p class="mw-search-exists">There is a page named <a href="https://example.invalid/Graph_algorithm">Graph algorithms</a></p>
            <div class="mw-search-result-heading"><a href="https://example.invalid/List_of_algorithms">List of algorithms</a></div>""")
        agent=AgentExecutor(None,mode='dom');agent.http_status={}
        trace=Trace(tmp_path/'traces');trace.plan_id='highlighted-result';trace.intent='FIND_DOCUMENT'
        _,result=agent._step(page,page.context,{'action':'search','query':'graph algorithms'},trace,1,None)
        assert result['postcondition']['result_candidates'][0]['text']=='Graph algorithms'
        assert Grounder(mode='dom')._dom(page,'open_result','top result')['href']=='https://example.invalid/Graph_algorithm'
        browser.close()
