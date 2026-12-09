from pathlib import Path
import json,time,hashlib
from pypdf import PdfReader
from playwright.sync_api import sync_playwright
O=Path('reports/FINAL_SYSTEM_VERIFICATION');path=Path('artifacts/collections/60af8380b96b457da5693fdd1ad987dc/state.json')
state=json.loads(path.read_text());expected={'https://arxiv.org/pdf/2211.09562v1','https://arxiv.org/pdf/2205.13273v1','https://arxiv.org/pdf/2106.15797v2'}
assert {f['url'] for f in state['files']}==expected
folder=Path('artifacts/downloads/research/9f8c78cb28a447689e8dac892bb34111').resolve()
assert all(Path(f['destination']).parent==folder and f['max_bytes']==52428800 for f in state['files'])
receipt={'authorization':'Explicit user approval in this chat for the three exact URLs, destinations and 50 MiB limits; agent operates actual Gradio batch button','targets':[{k:f[k] for k in ['url','destination','max_bytes']} for f in state['files']]}
(O/'external_batch_authorization.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome',headless=True);page=b.new_page(viewport={'width':1560,'height':1100});page.goto('http://127.0.0.1:7862/')
 page.get_by_text('Resume a saved collection',exact=True).click();page.get_by_role('textbox',name='Collection ID',exact=True).fill(state['id']);page.get_by_role('button',name='Load saved collection',exact=True).click()
 page.get_by_role('textbox',name='Status',exact=True).wait_for();deadline=time.monotonic()+15
 while page.get_by_role('textbox',name='Status',exact=True).input_value()!='AWAITING_APPROVAL' and time.monotonic()<deadline:page.wait_for_timeout(200)
 assert page.get_by_role('textbox',name='Status',exact=True).input_value()=='AWAITING_APPROVAL'
 assert page.locator('input[type=checkbox]:checked').count()==3
 page.screenshot(path=str(O/'external_batch_before.png'),full_page=True);started=time.perf_counter();page.get_by_role('button',name='Approve selected batch',exact=True).click()
 deadline=time.monotonic()+200;busy=False
 while time.monotonic()<deadline:
  page.wait_for_timeout(500);s=page.get_by_role('textbox',name='Status',exact=True).input_value();busy|=s=='RUNNING'
  current=json.loads(path.read_text())
  if not any(f['approval_status'] in ['available','pending'] for f in current['files']) and s!='RUNNING':break
 receipt.update(ui_status=s,elapsed_seconds=time.perf_counter()-started,result=current)
 receipt['files']=[]
 for f in current['files']:
  row={'url':f['url'],'status':f['download_status'],'error':f.get('error'),'path':f.get('file_path')}
  if f['download_status']=='verified':
   file=Path(f['file_path']);row.update(bytes=file.stat().st_size,sha256=hashlib.sha256(file.read_bytes()).hexdigest(),pages=len(PdfReader(file).pages))
  receipt['files'].append(row)
 page.screenshot(path=str(O/'external_batch_after.png'),full_page=True);b.close()
(O/'external_batch_verification.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');print('Actual approved downloads:',[(r['status'],r.get('bytes'),r.get('pages')) for r in receipt['files']])
