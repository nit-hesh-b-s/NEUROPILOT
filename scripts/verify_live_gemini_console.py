"""Real authenticated console acceptance in installed Chrome; never approve downloads."""
import argparse,json,time,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
CASES={
 'research':'Find five recent research papers about CNN-based medical image classification, select the three most relevant, open their abstracts, and download their PDFs after approval.',
 'dataset':'Find three public sentiment analysis datasets, compare their file formats and sizes, and download one suitable dataset after approval.',
 'github':'Search GitHub for five Python browser automation projects, compare their descriptions and popularity, and give me the best three with documentation links.',
 'documentation':'Find official Python asyncio documentation, open the relevant pages, and identify downloadable documentation files.',
 'combined':'Find research papers and public datasets related to image classification from appropriate websites, select the most relevant results, and generate a combined report.',
 'conversational':'I am working on a project involving recurrent neural networks. Find a few recent papers and useful datasets, prioritize reliable sources, and prepare the available documents for download.',
 'phrasing1':'Find two recent papers about transformer architectures, open their abstracts, and generate a report without downloading files.',
 'phrasing2':'Could you collect 2 recent research papers on transformer architectures, open the abstract pages, and give me a report? Do not download any files.',
 'phrasing3':'I need two recent transformer architecture research papers. Please find them, open their abstracts, and create a report; no downloads.',
 'phrasing4':'Please search for two papers about transformer architectures published recently, open their abstract pages, and report the results without downloading PDFs.',
 'phrasing5':'Collect a pair of recent research papers on transformer architectures, visit their abstracts, and provide a report only. Do not download anything.'}

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--case',action='append',choices=list(CASES));parser.add_argument('--port',type=int,default=7861)
 args=parser.parse_args();out=ROOT/'artifacts/autonomy/live_gemini'/uuid.uuid4().hex[:12];out.mkdir(parents=True)
 records=[]
 with sync_playwright() as p:
  browser=p.chromium.launch(channel='chrome',headless=True)
  for name,command in CASES.items():
   if args.case and name not in args.case:continue
   row={'case':name,'instruction':command,'external_downloads_approved':False,'browser':browser.version}
   page=browser.new_page(viewport={'width':1600,'height':1100})
   try:
    page.goto(f'http://127.0.0.1:{args.port}/?__theme=dark');page.get_by_label('Instruction',exact=True).wait_for(timeout=20000)
    assert 'Gemini key is not configured' not in page.locator('body').inner_text()
    before=set((ROOT/'artifacts/console_requests').glob('*.result.json'))
    page.get_by_label('Instruction',exact=True).fill(command);page.get_by_role('button',name='Run instruction',exact=True).click()
    deadline=time.monotonic()+210;result=None
    while time.monotonic()<deadline:
     status=page.get_by_label('Status',exact=True).input_value()
     if page.locator('body').inner_text().count('\nError\n')>=3:
      page.screenshot(path=str(out/(name+'_component_error.png')))
      raise RuntimeError('Gradio component rendering failed; no completion assumed')
     if status.upper() in ['SUCCESS','PARTIAL_SUCCESS','AWAITING_APPROVAL','FAILED','REJECTED','CLARIFICATION_REQUIRED']:
      row['ui_status']=status
      for path in set((ROOT/'artifacts/console_requests').glob('*.result.json'))-before:
       candidate=json.loads(path.read_text(encoding='utf-8'))
       if candidate.get('original_instruction')==command:result=candidate;break
      break
     page.wait_for_timeout(500)
    if result:
     row.update(status=result['status'],summary=result.get('summary'),state_path=result.get('state_path'),
       interpretation=result.get('interpretation'),task_summaries=result.get('task_summaries'),warnings=result.get('warnings'),error=result.get('error'))
     assert result['interpretation']['provider']=='Google Gemini API'
    else:
     row.update(status=row.get('ui_status','TIMEOUT'),visible_error=page.locator('body').inner_text()[-6000:])
    page.screenshot(path=str(out/(name+'.png')))
   except Exception as exc:row['error']=type(exc).__name__+': '+str(exc)
   records.append(row);(out/'results.json').write_text(json.dumps(records,indent=2),encoding='utf-8');print(json.dumps(row),flush=True);page.close()
  browser.close()
 print(json.dumps({'evidence':str(out)}),flush=True)
if __name__=='__main__':main()
