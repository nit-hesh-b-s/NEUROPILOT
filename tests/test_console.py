"""Console backend guards; no synthetic model predictions are reported as real API output."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.console import approval_payload,file_options,display,payload,retain_context,target_text

def test_file_approval_binds_exact_stored_target():
    s={'state_path':'synthetic-only','files':[{'id':'f','title':'fixture','url':'https://example.invalid/f.csv','destination':'fixture.csv','approval_status':'available'}]}
    p=approval_payload(s,'f',True)
    assert p['url']==s['files'][0]['url'] and p['user_confirmed'] is True
    assert file_options(s)==[('f | fixture','f')]
    with pytest.raises(ValueError):approval_payload(s,'changed',True)
    s['files'][0]['approval_status']='approved'
    with pytest.raises(ValueError):approval_payload(s,'f',True)

def test_research_pending_approval_uses_actual_pending_url():
    s={'state_path':'synthetic-only','papers':[{'arxiv_id':'unit','title':'Explicit fixture','approval_status':'pending','pending':{'url':'https://example.invalid/unit.pdf','folder':'fixture-only'}}]}
    p=approval_payload(s,'unit',False)
    assert p['url']=='https://example.invalid/unit.pdf' and not p['approved'] and not p['user_confirmed']

def test_no_results_or_images_are_invented():
    assert display({'status':'FAILED'})==([],[],None)


def test_results_keep_observed_metadata_without_mutating_screenshot_history():
    state={'screenshots':['actual-initial.png'],'results':[{'title':'Observed repo','url':'https://example.invalid/repo',
        'readme_url':'https://example.invalid/readme','stars':17,'file_formats':['.pdf'],
        'inspection':{'screenshot_path':'actual-final.png','status':'verified_html'}}]}
    rows,_,shot=display(state)
    assert rows[0]['README']==state['results'][0]['readme_url'] and rows[0]['GitHub stars']==17
    assert rows[0]['formats']=='.pdf' and shot=='actual-final.png'
    display(state)
    assert state['screenshots']==['actual-initial.png']


def test_csv_export_keeps_comparison_metadata(tmp_path):
    import csv
    from neuropilot.agent.discovery_runner import save
    row={'title':'Explicit synthetic repository','url':'https://example.invalid/repo','readme_url':'https://example.invalid/readme','stars':17}
    state=save({'state_path':str(tmp_path/'state.json'),'results':[row],'files':[]})
    with Path(state['reports']['results_csv']).open(encoding='utf-8-sig',newline='') as stream:
        exported=next(csv.DictReader(stream))
    assert exported['readme_url']==row['readme_url'] and exported['stars']=='17'


def test_simple_pdf_approval_preserves_pending_exact_target():
    pending={'url':'https://example.invalid/exact.pdf','folder':'synthetic-only'}
    state={'pending_download':pending}
    assert file_options(state)[0][1]=='current_pdf'
    assert approval_payload(state,'current_pdf',True)=={'action':'approve_download','pending':pending,'user_confirmed':True}
    assert not approval_payload(state,'current_pdf',False)['user_confirmed']
    assert pending['url'] in target_text(state,'current_pdf')
    with pytest.raises(ValueError):approval_payload(state,'different',True)


def test_navigation_context_restores_back_history_and_scroll():
    previous={'browser_context':{'history':['https://example.invalid/a','https://example.invalid/b']}}
    completed={'status':'success','final_url':'https://example.invalid/a','plan':{'intent':'NAVIGATE_BACK'},'viewport_state':{'scroll':[0,20]}}
    state=retain_context(completed,previous)
    assert state['browser_context']['history']==['https://example.invalid/a']
    request=payload({'kind':'existing','interpretation':{},'raw_bilstm_original':{},'original_instruction':'Scroll down.',
        'source_url':completed['final_url'],'browser_context':state['browser_context']})
    assert request['start_urls']==['https://example.invalid/a'] and request['viewport_state']['scroll']==[0,20]
    assert len(previous['browser_context']['history'])==2


def test_collection_navigation_keeps_actual_verified_page_sequence():
    r=retain_context({'status':'SUCCESS','final_url':'https://example.invalid/c',
        'navigation_history':['https://example.invalid/b','https://example.invalid/c']},
        {'browser_context':{'history':['https://example.invalid/a']}})
    assert r['browser_context']['history']==['https://example.invalid/a','https://example.invalid/b','https://example.invalid/c']


def test_readonly_repeated_links_to_same_target_are_one_action():
    from neuropilot.agent.grounding import Grounder
    rows=[{'index':0,'href':'https://example.invalid/doc','relevance_score':1},
          {'index':1,'href':'https://example.invalid/doc','relevance_score':1}]
    assert Grounder()._choose(rows,'open_result')['href']=='https://example.invalid/doc'

def test_compiled_payload_preserves_raw_neural_and_api_provenance():
    p={'kind':'discovery','goal':{'explicit':'synthetic'},'interpretation':{'provider':'explicit fixture'},'raw_bilstm_original':{'intent':'OUT_OF_SCOPE'}}
    r=payload(p)
    assert r['action']=='collection_start' and r['raw_bilstm_original']['intent']=='OUT_OF_SCOPE'
    assert 'user_confirmed' not in r
