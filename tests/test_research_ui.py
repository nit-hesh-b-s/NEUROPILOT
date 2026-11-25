"""Render real Streamlit widgets with an explicitly synthetic local fixture state."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.research_sources.fixture_data import records
from neuropilot.agent.research_report import save_reports


def test_pending_research_papers_render_approval_controls_without_nested_expanders(tmp_path):
    from streamlit.testing.v1 import AppTest
    root=Path(__file__).resolve().parents[1]
    trace=tmp_path/'trace.jsonl';trace.write_text('{"event":"explicit_synthetic_ui_test"}\n')
    papers=[]
    for r in records()[:3]:
        papers.append({'arxiv_id':r['id'],'title':r['title'],'authors':r['authors'],'abstract':r['abstract'],
            'published_date':r['date'],'abstract_url':r['abstract_url'],'pdf_url':r['pdf_url'],
            'abstract_verification':{'status':'not_requested'},'approval_status':'pending','download_status':'pending',
            'pending':{'url':r['pdf_url'],'folder':str(root/'artifacts/downloads/synthetic_ui_test')}})
    state={'id':'explicit_synthetic_ui','source':'LOCAL FICTIONAL TEST FIXTURE','status':'AWAITING_APPROVAL',
        'papers':papers,'trace_path':str(trace),'plan':{'stages':[]}}
    state['reports']=save_reports(state,tmp_path)
    app=AppTest.from_file(str(root/'src/neuropilot/agent/app.py'),default_timeout=20).run()
    assert not app.exception
    app.session_state['research_result']=state
    app.run()
    assert not app.exception
    assert [b.label for b in app.button if b.label.startswith('Confirm PDF')]==['Confirm PDF 1','Confirm PDF 2','Confirm PDF 3']
    assert any(b.label=='Cancel PDF 3' for b in app.button)
    # Real rerun preserves pending decisions and does not invent a saved file.
    app.run()
    assert not app.exception
    assert app.session_state['research_result']['papers'][0]['approval_status']=='pending'


def test_actual_preview_uses_configured_window_and_keeps_raw_model_separate():
    from streamlit.testing.v1 import AppTest
    from neuropilot.agent.goal_parser import EXAMPLE
    root=Path(__file__).resolve().parents[1]
    app=AppTest.from_file(str(root/'src/neuropilot/agent/app.py'),default_timeout=20).run()
    app.number_input[0].set_value(6).run()
    next(t for t in app.text_area if t.label=='Instruction').set_value(EXAMPLE).run()
    next(b for b in app.button if b.label=='Preview prediction and plan').click().run()
    assert not app.exception
    prepared=app.session_state['research_prepared']
    assert prepared['plan']['goal']['date_constraint']['months']==6
    assert prepared['plan']['goal']['requested_count']==3
    assert prepared['prediction']['checkpoint_sha256']
    assert 'prepared' not in app.session_state
