"""Actual Chrome dashboard tests; synthetic fixture batch, real recorded result, synthetic voice."""
import json,os,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from verify_autonomy_sources import decision
from neuropilot.agent.gemini_interpreter import compile_decision
from neuropilot.agent.collection_workflow import start
from neuropilot.agent.nlu import NLU
from playwright.sync_api import sync_playwright

def wait_status(page,value,timeout=90000):
    page.wait_for_function("v=>Array.from(document.querySelectorAll('textarea,input')).some(e=>e.value===v)",arg=value,timeout=timeout)

def main():
    out=ROOT/'artifacts/autonomy/dashboard'/uuid.uuid4().hex[:12];out.mkdir(parents=True)
    info={'provider':'EXPLICIT SYNTHETIC FIXTURE SCHEMA; not Gemini','original_instruction':'SYNTHETIC LOCAL TEST: three fictional papers, open abstracts and prepare PDFs',
          'decision':decision(topic='CNN-based image classification',count=3,selection_count=3)}
    prepared={**compile_decision(info,'https://arxiv.org'),'original_instruction':info['original_instruction']}
    state=start(prepared,NLU(),fixture=True,channel='chrome')
    evidence={'fixture_state_path':state['state_path'],'synthetic_fixture_download_approval':True,'physical_microphone_test':False}
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        evidence['browser']=browser.version;page=browser.new_page(viewport={'width':1600,'height':1100})
        page.goto('http://127.0.0.1:7863/?__theme=dark')
        page.get_by_text('Resume a saved collection',exact=True).click()
        page.get_by_label('Collection ID',exact=True).fill(state['id'])
        page.get_by_role('button',name='Load saved collection',exact=True).click();wait_status(page,'AWAITING_APPROVAL')
        page.screenshot(path=str(out/'batch_pending.png'))
        assert page.get_by_role('checkbox').count()==3
        page.get_by_role('button',name='Approve selected batch',exact=True).click();wait_status(page,'SUCCESS')
        final=json.loads(Path(state['state_path']).read_text(encoding='utf-8'))
        evidence['batch']={'status':final['status'],'summary':final['summary'],'receipts':len(final['batch_decisions'])}
        assert final['summary']['downloaded_verified']==3 and len(final['batch_decisions'])==1
        page.get_by_text('Resume a saved collection',exact=True).click();page.screenshot(path=str(out/'batch_verified.png'))
        # Actual live-recorded research results (no new download approval here).
        page.get_by_text('Resume a saved collection',exact=True).click()
        page.get_by_label('Collection ID',exact=True).fill('595564c031034e21b2304d2ef6ac06dd')
        page.get_by_role('button',name='Load saved collection',exact=True).click();wait_status(page,'SUCCESS')
        evidence['recorded_external_collection_display']='SUCCESS; already approved in user chat, not a new execution'
        page.screenshot(path=str(out/'real_research_results.png'))
        # Voice is a synthetic recording, using the real local recognizer and trained command path.
        page=browser.new_page(viewport={'width':1600,'height':1100});page.goto('http://127.0.0.1:7863/?__theme=dark')
        page.get_by_text('Voice instruction',exact=True).click();page.get_by_role('button',name='Upload file',exact=True).click()
        page.locator('input[type=file][accept*="audio"]').set_input_files(str(ROOT/'artifacts/voice_fixtures/open_wikipedia.wav'))
        page.locator('audio[src]').wait_for(state='attached',timeout=20000)
        page.get_by_role('button',name='Transcribe into editable instruction',exact=True).click()
        page.wait_for_function("()=>Array.from(document.querySelectorAll('textarea')).some(e=>e.value.toLowerCase().includes('wikipedia'))",timeout=30000)
        evidence['voice_transcript']=page.get_by_label('Instruction',exact=True).input_value()
        page.get_by_role('button',name='Run instruction',exact=True).click();wait_status(page,'success')
        evidence['voice_browser_status']=page.get_by_label('Status',exact=True).input_value()
        page.screenshot(path=str(out/'synthetic_voice.png'))
        # Actual state/history follow-up through the UI; no additional preview/approval click.
        page.get_by_label('Instruction',exact=True).fill('Scroll down 500 pixels.')
        page.get_by_role('button',name='Run instruction',exact=True).click();page.wait_for_timeout(500)
        wait_status(page,'success');evidence['followup_scroll_status']=page.get_by_label('Status',exact=True).input_value()
        page.screenshot(path=str(out/'followup_scroll.png'))
        browser.close()
    (out/'results.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8');print(json.dumps({'evidence':str(out),**evidence}),flush=True)
if __name__=='__main__':main()
