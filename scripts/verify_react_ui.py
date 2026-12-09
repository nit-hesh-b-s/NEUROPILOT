"""Real Chrome checks of the local React production build; only local fictional PDFs downloaded.

Prerequisites: serve_agent_fixture.py on 8766, start_react.py on 7865.
Creates a NEW isolated fixture collection, never edits retained user collections.
"""
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from playwright.sync_api import sync_playwright
from neuropilot.agent import gemini_interpreter as g,collection_workflow as w
from neuropilot.agent.nlu import NLU

OUT=ROOT/'reports/react_frontend'
OUT.mkdir(parents=True,exist_ok=True)
report={'checks':[],'errors':[],'scope':'Local Chrome; fictional fixture collection, real local execution. No Gemini calls or external downloads.'}

def check(name,value,detail=None):
    report['checks'].append({'name':name,'passed':bool(value),'detail':detail})
    print(name, 'PASS' if value else 'FAIL',flush=True)
    if not value:raise AssertionError(name+': '+str(detail))

def state(page):return page.request.get('http://127.0.0.1:7865/api/state').json()

def finish(page):
    deadline=time.time()+65
    while time.time()<deadline:
        s=state(page)
        if not s['busy']:
            page.wait_for_timeout(1000)
            return s
        page.wait_for_timeout(400)
    raise TimeoutError('Worker did not finish within 65 seconds')

def run(page,command):
    page.get_by_label('Instruction',exact=True).fill(command)
    page.get_by_role('button',name='Run instruction').click()
    return finish(page)

def main():
    decision={'task':'research','topic':'CNN-based image classification','count':2,'source':'auto','formats':['pdf'],
      'download':True,'file_count':0,'open_abstracts':True,'report':True,'readme':False,'compare_files':False,
      'public_only':True,'date_type':'recent','date_value':'','recent_months':12,'unsupported_constraints':[],'message':''}
    prepared=g.compile_decision({'provider':'Explicit automated local fixture schema (not Gemini)',
        'original_instruction':'Fictional local fixture only','decision':decision},'http://127.0.0.1:8766')
    prepared['original_instruction']='Fictional local fixture only'
    collection=w.start(prepared,NLU(),fixture=True,channel='chrome')
    check('Isolated local fixture prepared',collection['summary']['verified_results']==2,collection.get('warnings'))
    report['fixture_collection_id']=collection['id']
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        report['browser_version']=browser.version
        context=browser.new_context(viewport={'width':1366,'height':1000},accept_downloads=True)
        page=context.new_page();page.on('pageerror',lambda e:report['errors'].append(str(e)))
        response=page.goto('http://127.0.0.1:7865/')
        page.get_by_text('Backend connected',exact=True).wait_for()
        check('Production HTML',response.status==200)
        check('Empty instruction disabled',not page.get_by_role('button',name='Run instruction').is_enabled())
        page.keyboard.press('Tab')
        check('Keyboard focus visible',page.evaluate("getComputedStyle(document.activeElement).outlineStyle != 'none'"))
        page.get_by_text('Voice instruction',exact=False).first.click()
        page.get_by_label('Upload audio',exact=True).set_input_files(str(OUT/'synthetic_open_wikipedia.wav'))
        page.get_by_role('button',name='Transcribe into instruction',exact=True).click()
        page.get_by_role('status').filter(has_text='Transcript added.').wait_for(timeout=60000)
        transcript=page.get_by_label('Instruction',exact=True).input_value()
        report['synthetic_speech']={'spoken':'Open Wikipedia','recognized':transcript,
            'exact_wording':transcript.lower().strip(' .')=='open wikipedia',
            'note':'Synthetic Windows speech, not a physical microphone. Review/edit transcript before running.'}
        check('Real local transcription reaches editable instruction',bool(transcript),transcript)
        page.get_by_label('Instruction',exact=True).fill('Open Wikipedia')
        check('Transcript can be corrected before execution',page.get_by_label('Instruction',exact=True).input_value()=='Open Wikipedia')
        page.get_by_text('Voice instruction',exact=False).first.click()
        s=run(page,'Open http://127.0.0.1:8766/')
        check('Actual simple browser command',s['result'].get('status','').upper()=='SUCCESS',s['result'].get('reason') or s['result'].get('error'))
        check('Raw BiLSTM preserved',bool(s['prepared'].get('raw_bilstm_original',{}).get('checkpoint_sha256')))
        s=run(page,'Scroll down.')
        check('Scroll uses restored browser context',s['result'].get('status','').upper()=='SUCCESS',s['result'].get('reason'))
        s=run(page,'Find three recent research papers about neural networks and prepare their PDFs.')
        check('Unconfigured complex interpretation honest failure',s['result'].get('status')=='FAILED' and not s['rows'],s['result'].get('error'))
        page.get_by_role('button',name='Saved collections',exact=False).click()
        page.get_by_label('Collection ID',exact=True).fill('0'*32)
        page.get_by_role('button',name='Load saved collection',exact=True).click()
        page.get_by_role('alert').filter(has_text='Saved collection unavailable').wait_for()
        check('Restore error surfaced',True)
        page.get_by_label('Collection ID',exact=True).fill(collection['id'])
        page.get_by_role('button',name='Load saved collection',exact=True).click()
        page.wait_for_timeout(800)
        page.get_by_role('button',name='Workspace',exact=False).click()
        check('Restored recorded sources',len(state(page)['rows'])==2)
        page.get_by_label('Search all collected results').fill('no-such-result-xyz')
        check('All-result filter',page.get_by_text('No results match your search.',exact=True).is_visible())
        page.get_by_label('Search all collected results').fill('')
        page.get_by_role('button',name='Title order',exact=True).click()
        check('Title sort control',page.get_by_role('button',name='Title A–Z',exact=True).get_attribute('aria-pressed')=='true')
        before=state(page)
        check('Exact approval targets displayed',len(before['targets'])==2 and page.locator('.target').count()==2)
        check('No download before approval',all(not Path(t['destination']).exists() for t in before['targets']))
        page.get_by_role('button',name='Approve selected batch',exact=True).click()
        after=finish(page)
        check('Local fixture batch approval and verification',after['result'].get('summary',{}).get('downloaded_verified')==2,after['result'].get('warnings'))
        source=next(f for f in after['files'] if f['kind']=='source')
        source_link=page.locator('a.download-link').filter(has_text=source['name']).first
        with page.expect_download() as info:source_link.click()
        download=info.value
        downloaded=OUT/download.suggested_filename;download.save_as(downloaded)
        original=next(f['file_path'] for f in after['result']['files'] if Path(f['file_path']).name==source['name'])
        check('Browser source download exact SHA256',hashlib.sha256(downloaded.read_bytes()).hexdigest()==hashlib.sha256(Path(original).read_bytes()).hexdigest())
        check('Reports separate from source files',any(f['kind']=='report' and f['name'].endswith('.csv') for f in after['files']))
        for width,height,name in [(1920,1080,'desktop'),(1366,1000,'laptop'),(768,1024,'tablet'),(390,844,'mobile')]:
            page.set_viewport_size({'width':width,'height':height});page.evaluate('scrollTo(0,0)');page.wait_for_timeout(180)
            check('No page overflow '+name,page.evaluate('document.documentElement.scrollWidth <= innerWidth'),page.evaluate('[document.documentElement.scrollWidth,innerWidth]'))
            page.screenshot(path=str(OUT/(name+'.png')),full_page=True)
        page.get_by_role('button',name='Model metrics',exact=False).click()
        page.get_by_role('button',name='Load actual evaluation reports').click()
        page.get_by_text('bilstm validation',exact=True).wait_for()
        check('Actual artifact metrics rendered',True)
        page.get_by_role('button',name='Instruction guide',exact=False).click()
        check('Instruction rules navigation',page.get_by_text('Give your goal a little shape.',exact=True).is_visible())
        check('No JavaScript page errors',not report['errors'],report['errors'])
        context.close();browser.close()

if __name__=='__main__':
    try:main()
    finally:(OUT/'browser_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
