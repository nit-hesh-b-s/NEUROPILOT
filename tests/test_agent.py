"""Agent plan constraints and refusal behavior; no live sites or fake model metrics."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pytest
import jsonschema
from neuropilot.agent.planner import make_plan,validate_plan,UnsupportedInstruction,ClarificationNeeded,safe_url
from neuropilot.agent.executor import AgentExecutor,verify_pdf
from neuropilot.agent.grounding import Grounder


def prediction(intent,slots=(),accepted=True):
    return {'intent':intent,'slots':list(slots),'confidence':0.99,'accepted':accepted}


def test_out_of_scope_rejected_even_with_high_confidence():
    with pytest.raises(UnsupportedInstruction):
        make_plan('unsupported synthetic unit input',prediction('OUT_OF_SCOPE'))
    with pytest.raises(UnsupportedInstruction):
        make_plan('supported-looking synthetic input',prediction('SEARCH',accepted=False))


def test_planner_schema_rejects_arbitrary_execution():
    with pytest.raises(jsonschema.ValidationError):
        validate_plan({'id':'unit','command':'unit','intent':'SEARCH','workflow':'single',
                       'steps':[{'action':'execute','code':'arbitrary'}]})


@pytest.mark.parametrize('url',['javascript:alert(1)','file:///C:/secret','https://user:pass@example.com'])
def test_navigation_schemes_and_credentials_rejected(url):
    with pytest.raises(ValueError):
        safe_url(url)


def test_explicit_url_is_preserved_and_missing_query_asks():
    plan=make_plan('Open https://en.wikipedia.org/wiki/Main_Page',
        prediction('OPEN_WEBSITE',[{'type':'WEBSITE','text':'Open'}]))
    assert plan['steps'][0]['url']=='https://en.wikipedia.org/wiki/Main_Page'
    with pytest.raises(ClarificationNeeded):
        make_plan('Search',prediction('SEARCH'))


def test_supported_plan_and_multistep_schema():
    p=make_plan('Scroll down one page',prediction('SCROLL',[{'type':'DIRECTION','text':'down'},{'type':'AMOUNT','text':'one page'}]))
    assert p['steps'][0]['amount']==750
    p=make_plan('Search for unit topic on arxiv.org, open the top result, and download the PDF',
               prediction('SEARCH',[{'type':'QUERY','text':'unit topic'}]))
    assert p['workflow']=='arxiv_pdf'
    assert [s['action'] for s in p['steps']]==['navigate','search','open_result','download']
    validate_plan(p)


def test_download_cannot_escape_approved_folder(tmp_path):
    with pytest.raises(ValueError,match='approved root'):
        AgentExecutor(None,download_folder=tmp_path)


def test_invalid_pdf_and_ambiguity_are_refused(tmp_path):
    path=tmp_path/'invalid.pdf';path.write_bytes(b'not a PDF')
    with pytest.raises(ValueError,match='not a PDF'):
        verify_pdf(path)
    rows=[{'index':0,'href':'https://example.com/a.pdf','relevance_score':2},
          {'index':1,'href':'https://example.com/b.pdf','relevance_score':2}]
    with pytest.raises(ClarificationNeeded):
        Grounder()._choose(rows,'download')


def test_no_pdf_request_before_confirmation():
    class NeverRequest:
        def get(self,*args,**kwargs):
            pytest.fail('Unconfirmed PDF request was attempted')
    context=type('Context',(),{'request':NeverRequest()})()
    agent=AgentExecutor(None)
    result=agent._download(context,{'url':'https://example.com/paper.pdf','folder':str(agent.folder)},None)
    assert result['status']=='confirmation_required'


def test_site_scope_normalization_keeps_unsupported_semantics():
    from neuropilot.agent.nlu import normalize_scope
    assert normalize_scope('Search for unit topic on arxiv.org')=='Search for unit topic'
    assert normalize_scope('Find unit documents on Wikipedia')=='Find unit documents'
    assert normalize_scope('Delete files on Wikipedia')=='Delete files on Wikipedia'


def test_explicit_search_query_is_not_silently_shortened_by_slot_error():
    p=make_plan('Search for graph neural networks on arxiv.org',
                prediction('SEARCH',[{'type':'QUERY','text':'neural networks'}]),'https://arxiv.org')
    assert p['steps'][-1]['query']=='graph neural networks'


def test_nlu_punctuation_only_abstains_before_model_inference():
    from neuropilot.agent.nlu import NLU
    nlu=NLU.__new__(NLU)
    nlu.threshold=0.8
    result=nlu.predict('!!!')
    assert result['intent']=='OUT_OF_SCOPE'
    assert result['accepted'] is False
    assert result['slots']==[]
