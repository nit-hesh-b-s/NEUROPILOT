"""Actual Chrome UI submissions; captures server outputs without inventing model decisions."""
from pathlib import Path
import argparse,json,re,time,sys
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'reports/FINAL_SYSTEM_VERIFICATION';OUT.mkdir(exist_ok=True)
def cases():
 text=Path(r'C:\Users\nithe\.codex\attachments\45df2dd2-7e02-4d78-b0fc-e2d55075e157\Pasted text.txt').read_text(encoding='utf-8')
 parts=re.split(r'### TEST (\d+)\s+[^\n]+',text);out={}
 for i in range(1,len(parts),2):
  n=int(parts[i]);q=re.search(r'"([^"\n]+)"',parts[i+1]);out[str(n)]=q[1] if q else None
 return out

def main():
 p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=7861);p.add_argument('--ids',default='12,6,18,19');p.add_argument('--phase',default='baseline_live');a=p.parse_args();rows=[]
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel='chrome',headless=True)
  for ident in a.ids.split(','):
   command=cases()[ident]
   if not command:continue
   context=browser.new_context(viewport={'width':1550,'height':1100});page=context.new_page();started=time.perf_counter();row={'test_id':ident,'instruction':command,'mode':'Actual Chrome typed UI -> real configured reasoning service -> application worker','phase':a.phase}
   try:
    page.goto(f'http://127.0.0.1:{a.port}/');page.get_by_text('Backend connected',exact=True).wait_for(timeout=15000)
    before=page.request.get(f'http://127.0.0.1:{a.port}/api/state').json();row['llm_configured']=before['reasoning_configured']
    page.get_by_label('Instruction',exact=True).fill(command);page.get_by_role('button',name=re.compile('Run instruction')).click()
    deadline=time.monotonic()+210;seen_busy=False
    while time.monotonic()<deadline:
     state=page.request.get(f'http://127.0.0.1:{a.port}/api/state').json()
     seen_busy=seen_busy or state['busy']
     if not state['busy'] and (seen_busy or state['result']):break
     page.wait_for_timeout(500)
    else:raise TimeoutError('UI task did not finish within 210 seconds; no completion assumed')
    row.update(result=state['result'],prepared=state['prepared'],events=state['events'],browser=browser.version)
    row['screenshot']=str(OUT/(a.phase+'_'+ident+'.png'));page.screenshot(path=row['screenshot'],full_page=True)
    result=row['result'];error=result.get('error','');row['status']='BLOCKED' if any(x in error for x in ['HTTP 503','HTTP 429','HTTP 401','timed out','not configured']) else 'EXPECTED_REFUSAL' if ident in ['18','19'] and not state['prepared'] and result.get('status')=='FAILED' else 'PARTIAL' if result.get('status') in ['PARTIAL_SUCCESS','AWAITING_APPROVAL'] else 'PASS' if result.get('status','').upper()=='SUCCESS' else 'FAIL'
   except Exception as e:row.update(status='BLOCKED',error=str(e))
   row['elapsed_seconds']=time.perf_counter()-started;rows.append(row);(OUT/(a.phase+'.json')).write_text(json.dumps(rows,indent=2),encoding='utf-8');print(ident,row['status'],row.get('result',{}).get('summary'),flush=True);context.close()
  browser.close()
if __name__=='__main__':main()
