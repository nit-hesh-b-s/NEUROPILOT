"""Regression tests for the exact five user instructions; no invented source results."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from workflow_scenarios import SCENARIOS
from neuropilot.agent.goal_parser import parse_goal
from neuropilot.agent.discovery_parser import parse_discovery
from neuropilot.agent.planner import make_plan


def test_arxiv_abstract_pages_and_approval_clause():
    url,text=SCENARIOS['arxiv'];parsed=parse_goal(text)
    assert parsed['kind']=='research_collection',parsed
    goal=parsed['goal']
    assert goal['topic']=='transformer architectures' and goal['requested_count']==2
    assert goal['open_abstracts'] and goal['download_pdfs']
    assert goal['date_constraint']['months']==12


def test_hub_query_does_not_include_followup_instructions():
    url,text=SCENARIOS['huggingface'];g=parse_discovery(text,url)
    assert g['query']=='sentiment-analysis'
    assert g['result_limit']==1 and g['public_only'] and g['file_limit']==1
    assert set(g['extensions'])=={'.csv','.parquet'}


def test_repository_task_keeps_resource_type_and_readme_request():
    url,text=SCENARIOS['github'];g=parse_discovery(text,url)
    assert g['query']=='LSTM text classification'
    assert g['result_limit']==3 and g['resource_kind']=='project'
    assert g['include_readme'] and g['find_files'] and '.pdf' in g['extensions']


def test_dataset_comparison_and_prepare_one_archive():
    url,text=SCENARIOS['kaggle'];g=parse_discovery(text,url)
    assert g['query']=='image-classification'
    assert g['result_limit']==2 and g['compare_files'] and g['file_limit']==1
    assert g['download_requested'] and '.zip' in g['extensions']


def test_wikipedia_compound_is_not_reduced_to_back():
    url,text=SCENARIOS['wikipedia']
    plan=make_plan(text,{'intent':'NAVIGATE_BACK','slots':[],'accepted':True,'confidence':.99},url)
    assert [s['action'] for s in plan['steps']]==['search','open_result','scroll','back']
    assert plan['steps'][0]['query']=='convolutional neural networks'
    assert plan['routing']=='deterministic_browser_sequence'


def test_repo_metadata_uses_actual_readme_and_tree(monkeypatch):
    from neuropilot.agent import discovery_sources as source
    def response(url):
        if url.endswith('/readme'):
            import base64
            return {'html_url':'https://github.com/test/lstm/blob/main/README.md',
                    'download_url':'https://raw.githubusercontent.com/test/lstm/main/README.md',
                    'encoding':'base64','size':40,'content':base64.b64encode(b'Explicit test: LSTM text classification').decode()}
        return {'truncated':False,'tree':[{'type':'blob','path':'docs/manual.pdf','size':100}]}
    monkeypatch.setattr(source,'get_json',response)
    url,text=SCENARIOS['github'];goal=parse_discovery(text,url)
    row={'source':'GitHub API','repo':'test/lstm','branch':'main','url':'https://github.com/test/lstm','files':[]}
    source.enrich_source(row,goal)
    assert row['readme_status']=='found' and row['documentation_scan_status']=='completed'
    assert row['documentation_files'][0]['title']=='docs/manual.pdf'
    assert not row['tree_truncated']


def test_dataset_comparison_metadata_is_not_archive_size_assumption(monkeypatch):
    from neuropilot.agent import discovery_sources as source
    monkeypatch.setattr(source,'get_json',lambda url:{'datasetFiles':[{'name':'labels.csv','totalBytes':10},{'name':'image.jpg','totalBytes':20}],'nextPageToken':''})
    url,text=SCENARIOS['kaggle'];goal=parse_discovery(text,url)
    row={'source':'Kaggle API','dataset_ref':'test/data','url':'https://www.kaggle.com/datasets/test/data'}
    source.enrich_source(row,goal)
    assert row['file_formats']==['.csv','.jpg'] and row['listed_file_bytes']==30
    assert row['file_listing_complete']


def test_dataset_listing_reports_actual_sizes_and_pinned_revision(monkeypatch):
    from neuropilot.agent import discovery_sources as source
    def response(url):
        if '/tree/' in url:return [{'type':'file','path':'train.csv','size':1024},{'type':'file','path':'data/train.parquet','size':2048}]
        return {'sha':'test_revision'}
    monkeypatch.setattr(source,'get_json',response)
    row={'source':'Hugging Face API','dataset_ref':'test/sentiment','url':'https://huggingface.co/datasets/test/sentiment'}
    files=source.dataset_files(row,['.csv','.parquet'])
    assert len(files)==2 and files[0]['size_bytes']==1024
    assert '/resolve/test_revision/' in files[0]['url']
