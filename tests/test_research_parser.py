import sys
from pathlib import Path
from datetime import date
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.goal_parser import parse_goal,EXAMPLE
from neuropilot.agent.research_planner import make_research_plan,STAGES


def test_exact_user_goal():
    g=parse_goal(EXAMPLE,today=date(2026,11,25))['goal']
    assert g['topic']=='CNN-based image classification' and g['requested_count']==3
    assert g['date_range']['start']=='2025-11-25'
    assert g['sort_order']=='newest' and all(g[x] for x in ['open_abstracts','download_pdfs','generate_report'])
    assert [s['name'] for s in make_research_plan(EXAMPLE,g)['stages']]==STAGES


@pytest.mark.parametrize('command',['Open the website.','Search for graph algorithms.','Download the PDF.','Go back.'])
def test_simple_unchanged(command):
    assert parse_goal(command)['kind']=='simple'


@pytest.mark.parametrize('count',['0','21','twenty one','100'])
def test_out_of_bounds(count):
    assert parse_goal(f'Find {count} research papers about cats')['kind']=='clarification_required'


def test_missing_count_and_unsupported():
    assert parse_goal('Search for recent papers on image classification')['kind']=='clarification_required'
    assert parse_goal('Find 3 papers about CNN, email them to Bob')['kind']=='clarification_required'
    assert parse_goal('Find 3 papers about CNN published before the moon landing')['kind']=='clarification_required'


def test_dates_quotes_and_flags():
    p=parse_goal('Find the latest 2 papers about "Attention Is All You Need"')['goal']
    assert p['topic']=='"Attention Is All You Need"' and p['date_constraint'] is None
    assert not p['download_pdfs']
    g=parse_goal('Find 1 research paper about CNN published recently',recent_months=6,today=date(2026,3,31))['goal']
    assert g['date_range']['start']=='2025-09-30'
    assert parse_goal('Find 2 papers about CNN published in 2025',today=date(2026,11,25))['goal']['date_range']['end']=='2025-12-31'


def test_existing_compound_is_separate():
    assert parse_goal('Search for cats on arxiv.org, open the top result, and download the PDF')['kind']=='supported_compound'
