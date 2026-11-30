"""Live Chrome tests of the new console; external downloads stay pending."""
import argparse,json,time,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--case',action='append',choices=['github','research','dataset','documents'])
 parser.add_argument('--port',type=int,default=7861)
 args=parser.parse_args()
 out=ROOT/'artifacts/functional_rebuild/gradio_live'/uuid.uuid4().hex[:12];out.mkdir(parents=True,exist_ok=False)
 cases={'github':'Find five Python repositories for browser automation, compare their descriptions and popularity, and provide their documentation links.',
        'research':'Find three recent research papers about CNN-based image classification, open their abstracts, and provide a report.',
        'dataset':'Find three public sentiment analysis datasets, compare their available formats, and let me download the most relevant one.',
        'documents':'Find the official Python asyncio documentation, locate downloadable documentation files, and prepare them for download.'}
 cases={k:v for k,v in cases.items() if k in (args.case or ['github','research'])}
 records=[]
 with sync_playwright() as p:
  browser=p.chromium.launch(channel='chrome',headless=True)
  for name,command in cases.items():
   page=browser.new_page(viewport={'width':1600,'height':1100});record={'case':name,'instruction':command}
   try:
    page.goto(f'http://127.0.0.1:{args.port}/');page.get_by_role('button',name='Understand and preview',exact=True).wait_for(timeout=30000)
    assert 'Starting page URL' not in page.locator('body').inner_text()
    page.get_by_label('Instruction',exact=True).fill(command)
    page.get_by_role('button',name='Understand and preview',exact=True).click()
    deadline=time.monotonic()+60;status=page.get_by_label('Status',exact=True)
    while time.monotonic()<deadline and not status.input_value():page.wait_for_timeout(200)
    record['preview_status']=status.input_value()
    if record['preview_status'].startswith('Plan prepared'):
     before=set((ROOT/'artifacts/console_requests').glob('*.result.json'))
     page.get_by_role('button',name='Execute validated plan',exact=True).click()
     deadline=time.monotonic()+210;result=None
     while time.monotonic()<deadline:
      for path in set((ROOT/'artifacts/console_requests').glob('*.result.json'))-before:
       try:result=json.loads(path.read_text(encoding='utf-8'));break
       except (OSError,ValueError):pass
      if result:break
      page.wait_for_timeout(400)
     if result:
      record.update(status=result['status'],summary=result.get('summary'),state_path=result.get('state_path'),error=result.get('error'))
      page.wait_for_function("expected => Array.from(document.querySelectorAll('textarea,input')).some(e => e.value === expected)",arg=result['status'],timeout=20000)
     else:record.update(error='No completed worker result before timeout',visible_status=status.input_value())
    page.screenshot(path=str(out/(name+'.png')))
   except Exception as exc:record['error']=str(exc)
   records.append(record);(out/'results.json').write_text(json.dumps(records,indent=2),encoding='utf-8');print(json.dumps(record),flush=True);page.close()
  browser.close()
if __name__=='__main__':main()
