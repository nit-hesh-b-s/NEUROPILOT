"""New regressions: explicit fixture plans/bytes, never live LLM metrics or human labels."""
import io,json,sys,urllib.request,zipfile
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent import gemini_interpreter as g,file_downloads as f,research_runner as rr
from neuropilot.agent.goal_parser import parse_goal

def info(**kw):
 d={'task':'research','topic':'image classification','count':10,'selection_count':5,'source':'auto','formats':['pdf'],'download':False,'file_count':0,'open_abstracts':False,'report':True,'readme':False,'compare_files':False,'public_only':True,'date_type':'recent','date_value':'','recent_months':24,'unsupported_constraints':[],'message':'','selection_order':'relevance',**kw}
 return {'provider':'Explicit unit-test decision; not LLM output','original_instruction':'Find research resources','decision':d}

@pytest.mark.parametrize('count',[6,8,10,20])
def test_expanded_counts_preserve_pool_and_selected(count):
 p=g.compile_decision(info(count=count,selection_count=4),'https://www.bing.com')
 assert p['candidate_count']==count and p['plan']['goal']['requested_count']==4
 assert p['plan']['goal']['sort_order']=='relevance'
 assert parse_goal(f'Find {count} papers about CNN')['goal']['requested_count']==count

def test_newest_and_recent_are_separate_constraints():
 p=g.compile_decision(info(selection_order='newest'),'https://www.bing.com')
 assert p['plan']['goal']['sort_order']=='newest' and p['plan']['goal']['date_constraint']['months']==24

@pytest.mark.parametrize('available,expected',[(2,2),(4,4),(5,3),(7,3)])
def test_conditional_selection_both_branches(tmp_path,monkeypatch,available,expected):
 p=g.compile_decision(info(count=5,selection_count=3,condition={'minimum_candidates':5,'otherwise':'all_available'}),'https://www.bing.com')
 records=[{'arxiv_id':f'fixture{i}','title':'Explicit fixture paper','abstract':'Fictional unit input','abstract_url':'https://example.invalid/fixture','pdf_url':None,'authors':[],'published_date':'2026-01-01'} for i in range(available)]
 monkeypatch.setattr(rr.ArxivSource,'search',lambda self,goal:{'papers':records[:goal['requested_count']],'retrieved_count':available,'query_url':'fixture-only'})
 # Isolated state, no navigation/download actions and no neural results fabricated.
 from neuropilot.agent.trace import Trace
 monkeypatch.setattr(rr,'ROOT',tmp_path) if hasattr(rr,'ROOT') else None
 class NLU:
  def predict(self,*a):return {'source':'explicit unit stub'}
 s=rr.start_collection(p['plan'],NLU(),candidate_count=5,condition=p['condition'])
 assert len(s['papers'])==expected and s['status']=='SUCCESS'
 assert s['summary']['requested']==expected
 if available<5:assert s['conditional_explanation']

def test_python_documentation_alias_keeps_original_provenance():
 i=info(task='document',source='python_docs',topic='asynchronous programming asyncio',count=3,selection_count=3,formats=[],date_type='none')
 p=g.compile_decision(i,'https://www.bing.com');assert p['goal']['query']=='asyncio'
 assert p['interpretation']['decision']['topic']=='asynchronous programming asyncio'

@pytest.mark.parametrize('target',['http://127.0.0.1/x','http://169.254.169.254/x','http://192.168.1.1/x','http://localhost/x'])
def test_public_download_cannot_redirect_private(target):
 with pytest.raises(ValueError,match='local/private'):
  f.SafeRedirect().redirect_request(urllib.request.Request('https://example.invalid/public.csv'),None,302,'unit',{},target)

def target(tmp_path,monkeypatch):
 monkeypatch.setattr(f,'APPROVED_DOWNLOAD_ROOT',tmp_path)
 p={'url':'https://example.invalid/a.csv','destination':str(tmp_path/'a.csv'),'max_bytes':1024,'extension':'.csv'}
 a={'confirmed':True,'url':p['url'],'destination':p['destination']}
 class Response(io.BytesIO):headers={'Content-Type':'text/csv','Content-Length':'8'}
 monkeypatch.setattr(f,'open_url',lambda *a,**k:Response(b'x,y\n1,2\n'))
 return p,a

def test_competing_transfer_never_deletes_existing_part(tmp_path,monkeypatch):
 p,a=target(tmp_path,monkeypatch);part=Path(p['destination']+'.part');part.write_bytes(b'existing other transfer')
 with pytest.raises(FileExistsError):f.approved_download(p,a)
 assert part.read_bytes()==b'existing other transfer'

def test_failed_publication_removes_only_new_incomplete_file(tmp_path,monkeypatch):
 p,a=target(tmp_path,monkeypatch)
 import shutil
 def fail(src,dst):dst.write(b'partial');raise OSError('controlled disk failure')
 monkeypatch.setattr(shutil,'copyfileobj',fail)
 with pytest.raises(OSError,match='disk failure'):f.approved_download(p,a)
 assert not Path(p['destination']).exists() and not Path(p['destination']+'.part').exists()


def test_provider_schema_uses_supported_typed_enums():
    # Provider structured output accepts enum, not the untyped JSON-Schema const.
    def walk(schema):
        if isinstance(schema,dict):
            assert 'const' not in schema
            for value in schema.values():walk(value)
        elif isinstance(schema,list):
            for value in schema:walk(value)
    walk(g.SCHEMA)
    assert g.PROPERTIES['condition']['properties']['otherwise']=={'type':'string','enum':['all_available']}


def test_supported_research_constraints_are_validated_without_changing_raw_decision():
    raw=info(unsupported_constraints=['compare their publication dates','exclude irrelevant results'])
    p=g.compile_decision(raw,'https://www.bing.com')
    assert p['validated_constraints']==raw['decision']['unsupported_constraints']
    assert p['interpretation'] is raw
    with pytest.raises(ValueError):g.compile_decision(info(unsupported_constraints=['invent a citation impact score']),'https://www.bing.com')

def test_research_table_exposes_actual_authors_and_pdf_url():
    from neuropilot.agent.presentation import result_rows
    row=result_rows({'papers':[{'title':'Explicit test record','published_date':'2026-01-01','authors':['Fixture author'],'pdf_url':'https://example.invalid/paper.pdf'}]})[0]
    assert 'Fixture author' in row[3] and 'https://example.invalid/paper.pdf' in row[-1]

@pytest.mark.parametrize('url',['http://169.254.169.254/','http://192.168.1.1/','http://[fe80::1]/'])
def test_literal_private_navigation_and_file_requests_refuse(url):
    from neuropilot.agent.planner import safe_url
    with pytest.raises(ValueError,match='Private'):safe_url(url)
    with pytest.raises(ValueError,match='Private'):f.open_url(url)

def test_expansion_risk_is_rejected_before_archive_crc_scan(tmp_path):
    path=tmp_path/'ratio.zip'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('zeros.txt',b'0'*(2*1024*1024))
    with pytest.raises(ValueError,match='expansion'):f.validate_file(path,'.zip')

def test_truncated_parquet_magic_is_not_a_valid_container(tmp_path):
    path=tmp_path/'bad.parquet';path.write_bytes(b'PAR1')
    with pytest.raises(ValueError,match='footer'):f.validate_file(path,'.parquet')


def test_contextual_back_and_search_preserves_real_query_and_raw_prediction(monkeypatch):
    from neuropilot.agent import console
    raw={'intent':'OUT_OF_SCOPE','accepted':False,'source':'Explicit unit stub'}
    class NLU:
        def predict(self,*a):return raw
    monkeypatch.setattr(console,'nlu',lambda:NLU())
    monkeypatch.setattr(console,'interpret',lambda *a:pytest.fail('Explicit contextual continuation does not need a new API interpretation'))
    prior={'browser_context':{'history':['https://example.invalid/?q=solar','https://example.invalid/paper'],'last_query':'solar papers'}}
    p=console.prepare('Go back to the previous page and continue searching for related results.',prior)
    assert p['raw_bilstm_original'] is raw
    assert p['plan']['steps']==[{'action':'back'},{'action':'search','query':'solar papers'}]
    request=console.payload(p)
    assert len(request['start_urls'])==2 and request['command'].endswith('search for solar papers')
    assert p['original_instruction'].endswith('related results.')
    with pytest.raises(ValueError,match='previous page'):console.prepare('Go back to the previous page and continue searching for related results.',{})

def test_context_stores_only_observed_search_topic():
    from neuropilot.agent.console import retain_context
    state=retain_context({'status':'success','final_url':'https://example.invalid/?q=solar','plan':{'steps':[{'action':'search','query':'solar papers'}]}},{})
    assert state['browser_context']['last_query']=='solar papers'

def test_failed_compilation_preserves_actual_provider_decision_trace(monkeypatch):
    from neuropilot.agent import console
    raw={'intent':'OUT_OF_SCOPE','accepted':False}
    class NLU:
        def predict(self,*a):return raw
    monkeypatch.setattr(console,'nlu',lambda:NLU());monkeypatch.setattr(console,'configured',lambda:True)
    provided=info(unsupported_constraints=['unsupported unit operation'])
    monkeypatch.setattr(console,'interpret',lambda *a:provided)
    with pytest.raises(g.GeminiError) as e:console.prepare('Explicit unit instruction')
    assert e.value.interpretation is provided and Path(e.value.trace_path).is_file()
    record=json.loads(Path(e.value.trace_path).read_text().splitlines()[0])
    assert record['interpretation']==provided and record['raw_bilstm_original']==raw


def test_actual_format_filter_excludes_dataset_without_requested_file():
    from neuropilot.agent.discovery_parser import parse_discovery
    from neuropilot.agent.discovery_runner import start
    from neuropilot.agent.nlu import NLU
    goal=parse_discovery('Find two public datasets about CNN, identify CSV files','http://127.0.0.1:8766/final_verification/datasets.html',inspect_pages=2)
    state=start(goal,NLU(),channel='chrome')
    assert len(state['results'])==1 and 'CSV' in state['results'][0]['title']
    assert state['format_exclusions'] and 'json_dataset.html' in state['format_exclusions'][0]['url']
    assert all(f['extension']=='.csv' for f in state['files'])


def test_known_dataset_format_constraint_uses_inspected_file_filter():
    p=g.compile_decision(info(task='dataset',formats=['csv','parquet'],date_type='none',unsupported_constraints=['exclude datasets that do not offer these formats']),'https://www.bing.com')
    assert p['goal']['extensions']==['.csv','.parquet'] and p['validated_constraints']
    with pytest.raises(ValueError):g.compile_decision(info(task='dataset',formats=[],date_type='none',unsupported_constraints=['exclude datasets that do not offer these formats']),'https://www.bing.com')

def test_collection_zero_matches_are_partial_search_not_runtime_failure(monkeypatch):
    from neuropilot.agent import collection_workflow as cw
    child={'status':'PARTIAL_SUCCESS','goal':{'requested_count':20},'papers':[],'shortfall':'No genuine matches; none invented.'}
    monkeypatch.setattr(cw,'child_state',lambda c:child)
    state=cw.refresh({'children':[{'id':'0','kind':'research'}],'running':False})
    assert state['status']=='PARTIAL_SUCCESS' and state['summary']['selected']==0
    child['status']='FAILED';child['error']='Actual source unavailable'
    assert cw.refresh({'children':[{'id':'0','kind':'research'}],'running':False})['status']=='FAILED'


def test_unspecified_file_count_stays_available_not_invented_quantity():
    p=g.compile_decision(info(task='dataset',count=5,selection_count=3,formats=['csv'],date_type='none',download=True,file_count=0),'https://www.bing.com')
    assert p['candidate_count']==5 and p['goal']['result_limit']==3
    assert p['goal']['file_limit'] is None and 'prepare available files' in p['canonical_instruction']

def test_api_overfetches_real_candidates_before_public_format_filter(monkeypatch):
    from neuropilot.agent import discovery_sources as sources
    from urllib.parse import parse_qs,urlparse
    queries=[]
    monkeypatch.setattr(sources,'get_json',lambda u:queries.append(u) or [])
    sources.api_search('huggingface',{'query':'sentiment analysis','result_limit':5,'public_only':True})
    assert int(parse_qs(urlparse(queries[0]).query)['limit'][0])>=15


def test_dataset_metadata_selection_supported_but_quality_claims_rejected():
    p=g.compile_decision(info(task='dataset',date_type='none',count=5,selection_count=1,formats=[],compare_files=True,unsupported_constraints=['select the most suitable dataset for text classification']),'https://www.bing.com')
    assert p['candidate_count']==5 and p['goal']['result_limit']==1 and p['goal']['compare_files']
    with pytest.raises(ValueError):g.compile_decision(info(task='dataset',date_type='none',compare_files=True,unsupported_constraints=['guarantee the highest accuracy dataset']),'https://www.bing.com')


def test_combined_file_preparation_inherited_without_fabricating_raw_fields():
    leaf=info(task='dataset',date_type='none',count=2,selection_count=2,formats=[],download=False)['decision']
    research=info(count=2,selection_count=2,download=False)['decision']
    raw=info(task='combined',download=True,subtasks=[research,leaf])
    p=g.compile_decision(raw,'https://www.bing.com')
    assert p['children'][0]['plan']['goal']['download_pdfs']
    assert p['children'][1]['goal']['download_requested']
    assert p['children'][1]['interpretation']['decision']['download'] is False
    assert p['interpretation'] is raw


def test_explicit_navigation_validates_url_even_when_neural_intent_rejects():
    from neuropilot.agent.planner import make_plan
    raw={'intent':'OUT_OF_SCOPE','accepted':False}
    p=make_plan('Open http://127.0.0.1:8769/slow',raw)
    assert p['steps']==[{'action':'navigate','url':'http://127.0.0.1:8769/slow'}]
    assert raw=={'intent':'OUT_OF_SCOPE','accepted':False}
    with pytest.raises(ValueError):make_plan('Open http://169.254.169.254/secret',raw)
    with pytest.raises(ValueError):make_plan('Open https://example.invalid/ and delete files',raw)


def test_supported_aggregate_and_format_constraints_still_reject_unknown_operations():
    research=info(count=2,selection_count=2)['decision']
    dataset=info(task='dataset',date_type='none',count=1,selection_count=1,formats=['csv'])['decision']
    p=g.compile_decision(info(task='combined',subtasks=[research,dataset],unsupported_constraints=['rank separately','create a combined CSV report','compare results by source']),'https://www.bing.com')
    assert len(p['children'])==2 and len(p['validated_constraints'])==3
    p=g.compile_decision(info(task='dataset',date_type='none',formats=['csv'],unsupported_constraints=['Exclude datasets with unverified formats']),'https://www.bing.com')
    assert p['goal']['extensions']==['.csv']
    with pytest.raises(ValueError):g.compile_decision(info(task='dataset',date_type='none',unsupported_constraints=['bypass sign-in']),'https://www.bing.com')


def test_official_documentation_subject_list_is_bounded_not_action_injection():
    p=g.compile_decision(info(task='document',date_type='none',source='python_docs',count=3,selection_count=3,formats=[],topic='Python asyncio documentation reference sections on tasks, event loops and synchronization primitives'),'https://www.bing.com')
    assert p['kind']=='combined' and len(p['children'])==3
    assert [c['goal']['query'] for c in p['children']]==['asyncio tasks','asyncio event loops','asyncio synchronization primitives']
    with pytest.raises(ValueError):g.compile_decision(info(task='document',date_type='none',source='python_docs',topic='asyncio, execute code'),'https://www.bing.com')


def test_exact_phrase_is_not_silently_loosened_to_individual_terms():
    raw=info(count=20,selection_count=20,topic='quantum kiwi convolutional bioprocessor',unsupported_constraints=['include only genuinely relevant matches'])
    raw['original_instruction']='Find twenty papers that exactly match the phrase quantum kiwi convolutional bioprocessor on an academic source, and include only genuinely relevant matches.'
    p=g.compile_decision(raw,'https://www.bing.com')
    assert p['plan']['goal']['topic']=='"quantum kiwi convolutional bioprocessor"'


def test_literal_search_and_explicit_section_navigation_have_bounded_steps():
    from neuropilot.agent.planner import make_plan
    raw={'intent':'OUT_OF_SCOPE','accepted':False}
    assert make_plan('Search for neural networks.',raw,'http://127.0.0.1:8766/')['steps']==[{'action':'search','query':'neural networks'}]
    p=make_plan('Open https://docs.python.org/3/library/asyncio.html, then navigate to the section about event loops and return the final URL.',raw)
    assert [s['action'] for s in p['steps']]==['navigate','open_result'] and p['steps'][1]['target']=='event loops'


def test_official_reference_ranking_uses_module_path_and_specific_section():
    from neuropilot.agent.discovery_sources import ranked
    goal={'query':'asyncio task scheduling section','resource_kind':'document'}
    rows=[{'title':'asyncio and free-threaded Python','url':'https://docs.python.org/3/library/asyncio-threading.html','snippet':'task scheduling'},
          {'title':'Coroutines and Tasks','url':'https://docs.python.org/3/library/asyncio-task.html','snippet':'scheduling'}]
    assert ranked(rows,goal)[0]['title']=='Coroutines and Tasks'
    sync={'title':'Synchronization Primitives','url':'https://docs.python.org/3/library/asyncio-sync.html','snippet':''}
    assert ranked([sync],{'query':'asyncio synchronization primitives section','resource_kind':'document'})


def test_actual_explicit_navigation_sequence_accepts_navigate_step():
    from neuropilot.agent.executor import AgentExecutor
    from neuropilot.agent.nlu import NLU
    nlu=NLU();result=AgentExecutor(nlu,browser_channel='chrome').run('Open http://127.0.0.1:8766/, then navigate to the section about Home and return the final URL.')
    assert result['steps']>=1 and result.get('reason')!="'navigate'"


def test_return_offered_documentation_links_does_not_require_download_approval():
    from neuropilot.agent.collection_workflow import normalize_document_identification
    raw=info(task='document',count=1,selection_count=1,topic='asyncio synchronization primitives',source='python_docs',date_type='none',formats=[],download=True)
    raw['original_instruction']='Find official Python asyncio documentation and return the verified page URLs and any offered downloadable documentation.'
    task=g.compile_decision(raw,'https://www.bing.com');effective,note=normalize_document_identification(task)
    assert note and effective['goal']['find_files'] and not effective['goal']['download_requested']
    assert raw['decision']['download'] is True
