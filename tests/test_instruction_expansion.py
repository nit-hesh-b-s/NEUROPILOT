"""Offline grammar/UI regressions, not claims about live external availability."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.instruction_guide import EXAMPLES,RULES,guide_text
from neuropilot.agent.discovery_parser import parse_discovery
from neuropilot.agent.browser_sequence import browser_sequence
from neuropilot.agent.discovery_runner import provider_queue,make_plan
from neuropilot.agent.discovery_sources import scoped_query
from neuropilot.agent.goal_parser import parse_goal
from neuropilot.agent.planner import validate_plan

@pytest.mark.parametrize('label,url,command',EXAMPLES,ids=[x[0] for x in EXAMPLES])
def test_all_published_forms_route(label,url,command):
    research=parse_goal(command)
    if research['kind']=='research_collection':
        assert 1<=research['goal']['requested_count']<=5
    elif sequence:=browser_sequence(command,url):
        validate_plan(sequence)
        assert parse_discovery(command,url) is None
    else:
        goal=parse_discovery(command,url)
        assert goal and goal['query']
        assert make_plan(goal)['goal']==goal
        assert goal['original_instruction']==command

@pytest.mark.parametrize('command,actions',[
('Search for optimization, open the first result',['search','open_result']),
('Please search for optimization and open the top result and scroll up 200 pixels',['search','open_result','scroll']),
('Could you look up optimization, open the article, and go back.',['search','open_result','back']),
])
def test_bounded_sequences(command,actions):
    assert [s['action'] for s in validate_plan(browser_sequence(command,'https://en.wikipedia.org'))['steps']]==actions

@pytest.mark.parametrize('command',[
'Search for cats, open the article, and delete the page',
'Search for cats, open the article, scroll down 5001 pixels',
'Search for cats, open the article, go back, scroll down',
])
def test_unknown_sequence_actions_are_not_silently_ignored(command):
    with pytest.raises(ValueError):browser_sequence(command,'https://en.wikipedia.org')

def test_fallback_scope_and_optout():
    goal=parse_discovery('Find two PDF reports about air pollution','https://www.who.int/')
    assert provider_queue(goal)==['website','bing','duckduckgo']
    assert scoped_query(goal,'bing')=='site:www.who.int air pollution filetype:pdf'
    assert provider_queue({**goal,'allow_fallback':False})==['website']
    local=parse_discovery('Find files about cats','http://127.0.0.1:8766/')
    assert provider_queue(local)==['website']

@pytest.mark.parametrize('name,formats',[
('spreadsheets',{'.xlsx','.xls','.csv','.tsv'}),
('presentations',{'.pptx','.pdf'}),
])
def test_resource_formats(name,formats):
    g=parse_discovery('Find two '+name+' about climate change and prepare one file for download approval','https://bing.com')
    assert g['query']=='climate change' and set(g['extensions'])==formats

def test_guide_has_rules_and_original_examples():
    assert len(EXAMPLES)>=16 and len(RULES)>=10
    assert 'No approval is implied' in guide_text()
    assert 'DNS failures' in guide_text()

def test_guide_renders_without_exposing_code():
    from streamlit.testing.v1 import AppTest
    root=Path(__file__).resolve().parents[1]
    app=AppTest.from_file(str(root/'src/neuropilot/agent/app.py'),default_timeout=30).run()
    assert not app.exception
    assert any(b.label=='Download instruction guide' for b in app.get('download_button'))
    assert not app.tabs[0].get('code')


def test_requested_one_file_does_not_require_two_downloads():
    from neuropilot.agent.discovery_runner import refresh
    state={'goal':{'result_limit':2,'file_limit':1,'download_requested':True},
           'results':[{'title':'Explicit test dataset A'},{'title':'Explicit test dataset B'}],
           'files':[{'download_status':'verified','approval_status':'approved'}]}
    assert refresh(state)['status']=='SUCCESS'

def test_real_chrome_hidden_search_field_does_not_create_ambiguity(tmp_path):
    from playwright.sync_api import sync_playwright
    from neuropilot.agent.discovery_sources import browser_search
    from neuropilot.agent.trace import Trace
    from types import SimpleNamespace
    html="""<main><form onsubmit="event.preventDefault();document.querySelector('#results').innerHTML='<h2><a href=/asyncio>asyncio tutorial - synthetic fixture</a></h2>';history.replaceState(null,'','?q='+document.querySelector('#visible').value)">
    <input name=q style="display:none"><input id=visible name=q type=search><button>Search</button></form><div id=results></div></main>"""
    class Grounder:
        def ground(self,*a,**k):raise AssertionError('Unique visible field should be used')
    agent=SimpleNamespace(grounder=Grounder(),_capture=lambda *a:None)
    goal=parse_discovery('Search for asyncio tutorials','https://fixture.example/',default_count=1)
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page()
        page.route('https://fixture.example/**',lambda route:route.fulfill(body=html,content_type='text/html'))
        response=browser_search(page,goal,'website',agent,Trace(tmp_path/'trace'))
        assert response['search_submitted'] and response['search_error'] is None
        assert len(response['rows'])==1 and response['rows'][0]['url']=='https://fixture.example/asyncio'
        browser.close()
