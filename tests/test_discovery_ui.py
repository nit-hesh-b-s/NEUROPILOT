"""Real Streamlit state/rendering checks; no synthetic success metrics."""
import sys
from pathlib import Path
from streamlit.testing.v1 import AppTest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

ROOT=Path(__file__).resolve().parents[1]
def preview(app,command):
    next(t for t in app.text_area if t.label=='Instruction').set_value(command).run()
    next(b for b in app.button if b.label=='Preview prediction and plan').click().run()
    assert not app.exception
    return app.session_state['discovery_prepared']


def test_screenshot_routes_without_neural_prediction_fabrication():
    app=AppTest.from_file(str(ROOT/'src/neuropilot/agent/app.py'),default_timeout=25).run()
    next(t for t in app.text_input if t.label=='Starting page URL').set_value('https://www.google.com').run()
    p=preview(app,'give me the top results on MCP server projects')
    assert p['goal']['workflow_type']=='search_collect' and p['goal']['query']=='MCP server projects'
    assert p['prediction']['original_input']=='give me the top results on MCP server projects'
    assert p['prediction']['checkpoint_sha256']
    assert any(b.label=='Run search and collect' and not b.disabled for b in app.button)
    assert not app.tabs[0].get('json')  # Metrics tab intentionally retains actual report JSON.
    next(t for t in app.text_area if t.label=='Instruction').set_value('Give me results on a different topic').run()
    assert next(b for b in app.button if b.label=='Run search and collect').disabled
    next(t for t in app.text_area if t.label=='Instruction').set_value('give me the top results on MCP server projects').run()
    assert not next(b for b in app.button if b.label=='Run search and collect').disabled
    next(n for n in app.number_input if n.label=='Maximum pages to inspect').set_value(3).run()
    assert next(b for b in app.button if b.label=='Run search and collect').disabled


def test_original_pdf_preview_is_not_hijacked():
    app=AppTest.from_file(str(ROOT/'src/neuropilot/agent/app.py'),default_timeout=25).run()
    next(t for t in app.text_input if t.label=='Starting page URL').set_value('http://127.0.0.1:8766/paper.html').run()
    next(t for t in app.text_area if t.label=='Instruction').set_value('Download the PDF.').run()
    next(b for b in app.button if b.label=='Preview prediction and plan').click().run()
    assert not app.exception
    assert app.session_state['prepared']['plan']['steps'][0]['action']=='download'
    assert any(b.label=='Run plan' for b in app.button)
