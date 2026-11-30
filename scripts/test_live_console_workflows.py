"""Actual installed Chrome tests of the authenticated existing app; never approve files."""
import json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
CASES={
'research':'Find three recent research papers about CNN-based image classification, open their abstracts, download the approved PDFs, and generate a report.',
'dataset':'Find three public sentiment analysis datasets, compare their available formats, and let me download the most relevant one.',
'github':'Find five Python repositories for browser automation, compare their descriptions and popularity, and provide their documentation links.',
'documents':'Find the official Python asyncio documentation, locate downloadable documentation files, and prepare them for download.'}
def main():
 out=ROOT/'artifacts/functional_rebuild/live_cases';out.mkdir(parents=True,exist_ok=True);records=[]
 with sync_playwright() as p:
  browser=p.chromium.launch(channel='chrome',headless=True)
  for name,command in CASES.items():
   page=browser.new_page(viewport={'width':1500,'height':1100})
   record={'case':name,'instruction':command,'external_downloads_approved':False}
   try:
    page.goto('http://127.0.0.1:8503/');page.get_by_text('Existing interpreter',exact=True).wait_for(timeout=30000)
    page.get_by_text('Existing interpreter',exact=True).click();page.get_by_role('option',name='Gemini API',exact=True).click()
    page.get_by_label('Instruction',exact=True).fill(command)
    page.get_by_role('button',name='Preview prediction and plan',exact=True).click()
    page.wait_for_timeout(800);page.wait_for_function("document.querySelector('[data-testid=stApp]')?.getAttribute('data-test-script-state')==='notRunning'",timeout=60000)
    button=page.get_by_role('button',name='Run research collection' if name=='research' else 'Run search and collect',exact=True)
    record['preview_passed']=bool(button.count() and button.is_enabled())
    if not record['preview_passed']:
     record['errors']=page.locator('[data-testid=stAlert]').all_inner_texts()
    else:
     requests=ROOT/'artifacts/agent_requests';before=set(requests.glob('*.result.json'))
     button.click();deadline=time.monotonic()+210;result=None
     while time.monotonic()<deadline:
      added=set(requests.glob('*.result.json'))-before
      for target in added:
       try:
        req=json.loads(target.with_name(target.name.replace('.result.json','.json')).read_text(encoding='utf-8'))
        if req.get('action') not in ['research_start','discovery_start']:continue
        result=json.loads(target.read_text(encoding='utf-8'));break
       except (OSError,ValueError):pass
      if result:break
      page.wait_for_timeout(500)
     if not result:raise TimeoutError('Actual browser worker did not finish within the test limit; no success assumed')
     record.update(status=result['status'],summary=result.get('summary'),state_path=result.get('state_path'),source=result.get('actual_provider',result.get('source')),error=result.get('error'),warnings=result.get('warnings',[]))
    page.screenshot(path=str(out/(name+'.png')))
   except Exception as exc:record['error']=type(exc).__name__+': '+str(exc)
   finally:
    page.close();records.append(record);(out/'results.json').write_text(json.dumps(records,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
  browser.close()
if __name__=='__main__':main()
