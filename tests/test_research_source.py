import sys
from pathlib import Path
from datetime import date
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.goal_parser import parse_goal,EXAMPLE
from neuropilot.agent.research_sources.arxiv_source import parse_atom,select_papers,search_query,ArxivSource,SourceError


def atom(entries):
    return ('<feed xmlns="http://www.w3.org/2005/Atom">'+''.join(entries)+'</feed>').encode()


def entry(id='2601.12345v1',published='2026-03-01',title='CNN image classification',abstract='Convolutional neural network image classification.',pdf=True):
    return f'<entry><id>http://arxiv.org/abs/{id}</id><title>{title}</title><summary>{abstract}</summary><published>{published}T00:00:00Z</published><updated>2026-05-01T00:00:00Z</updated><author><name>Explicit test author</name></author>'+ (f'<link title="pdf" href="http://arxiv.org/pdf/{id}"/>' if pdf else '')+'</entry>'


def goal():return parse_goal(EXAMPLE,today=date(2026,11,25))['goal']


def test_atom_dedup_missing_pdf_and_dates():
    rows,errors=parse_atom(atom([entry(),entry(id='2601.12345v2'),entry(id='2602.12345',pdf=False)]))
    assert len(rows)==2 and rows[0]['authors']==['Explicit test author']
    assert rows[1]['pdf_url'] is None and rows[0]['pdf_url'].startswith('https://arxiv.org/pdf/')
    assert not errors
    picked,candidates,excluded=select_papers(rows+[dict(rows[0],arxiv_id='old',published_date='2020-01-01')],goal())
    assert len(picked)==2 and excluded[0]['id']=='old'


def test_rank_relevance_and_no_fillers():
    rows,_=parse_atom(atom([entry(),entry(id='2602.12345',published='2026-05-01'),entry(id='2603.12345',title='Quantum chemistry',abstract='Unrelated work.')]))
    selected,_,excluded=select_papers(rows,goal())
    assert [x['arxiv_id'] for x in selected]==['2602.12345','2601.12345v1']
    assert len(excluded)==1


def test_empty_and_invalid_metadata():
    assert parse_atom(atom([]))==([],[])
    assert not parse_atom(atom([entry(abstract='')]))[0]
    with pytest.raises(SourceError):parse_atom(b'not xml')


def test_query_is_bounded_and_dates_explicit():
    q=search_query(goal())
    assert 'submittedDate:[202511250000 TO 202611252359]' in q
    assert 'convolutional neural network' in q and 'all:"image"' in q


def test_network_error_is_not_a_fake_result(tmp_path,monkeypatch):
    import urllib.error
    def fail(*a,**k):raise urllib.error.URLError('controlled offline')
    monkeypatch.setattr('urllib.request.urlopen',fail)
    with pytest.raises(SourceError,match='controlled offline'):ArxivSource(cache_dir=tmp_path).search(goal())
    assert not list(tmp_path.glob('*.json'))


def test_foreign_pdf_and_future_date_are_not_approved():
    body=atom([entry()]).replace(b'http://arxiv.org/pdf/',b'https://example.invalid/pdf/')
    rows,_=parse_atom(body);assert rows[0]['pdf_url'] is None
    selected,_,excluded=select_papers([dict(rows[0],published_date='2027-01-01')],goal())
    assert not selected and excluded


def test_injected_goal_plan_refused():
    from neuropilot.agent.research_planner import make_research_plan
    g=goal();g['requested_count']=5
    with pytest.raises(ValueError,match='original'):make_research_plan(EXAMPLE,g)
