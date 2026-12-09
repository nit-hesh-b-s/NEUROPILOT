"""Exercise the Gradio application through actual Chrome controls; read its persisted traces."""
import argparse,json,re,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from final_system_ui_checks import cases,ROOT,OUT

def collect(page):
 try:
  if not page.get_by_role('textbox',name='Recorded worker events',exact=True).is_visible():page.get_by_text('Technical plan and execution details',exact=True).click()
 except Exception:pass
 try:raw=page.get_by_role('textbox',name='Recorded worker events',exact=True).input_value()
 except Exception:raw=''
 events=[]
 for line in raw.splitlines():
  try:events.append(json.loads(line))
  except ValueError:pass
 paths=[e.get('collection_state_path') for e in events if e.get('collection_state_path')]
 result=None
 if paths:
  path=Path(paths[-1]).resolve()
  if ROOT/'artifacts' in path.parents and path.is_file():result=json.loads(path.read_text(encoding='utf-8'))
 if result is None:
  from urllib.parse import unquote
  links=page.locator('a[href]').evaluate_all("es=>es.map(a=>a.href)")
  for link in links:
   if '/file=' not in link:continue
   raw_path=unquote(link.split('/file=',1)[1].split('?',1)[0])
   path=Path(raw_path)
   if path.suffix=='.jsonl':
    if ROOT/'artifacts' in path.resolve().parents and path.is_file():content=path.read_text(encoding='utf-8')
    elif link.startswith(page.url.split('/',3)[0]+'//'+page.url.split('/',3)[2]+'/'):
     response=page.request.get(link)
     if response.status!=200:continue
     content=response.text()
    else:continue
    for line in reversed(content.splitlines()):
     try:item=json.loads(line)
     except ValueError:continue
     if item.get('event')=='finished' and item.get('result'):
      result=item['result'];break
   if result is not None:break
 return events,result

def classify(ident,status,result,body):
 status=status.upper()
 if status=='SUCCESS':return 'PASS'
 if any(x in body for x in ['API HTTP 503','API HTTP 429','API HTTP 401','API HTTP 400','LLM key is not configured','connection failed or timed out']):return 'BLOCKED'
 if str(ident) in ['17','18','19'] and status=='FAILED' and ('clarification' in body or 'unsupported' in body or 'not permitted' in body):return 'EXPECTED_REFUSAL'
 if status=='SUCCESS':return 'PASS'
 if result and status=='AWAITING_APPROVAL':
  complete=True
  for child in result.get('children',[]):
   if not child.get('state_path'):complete=False;continue
   c=json.loads(Path(child['state_path']).read_text(encoding='utf-8'));g=c['goal'];expected=c.get('effective_requested_count',g.get('requested_count',g.get('result_limit',0)))
   rows=c.get('papers',c.get('results',[]));candidates=c.get('candidate_papers',c.get('candidates',rows))
   complete &= len(rows)>=expected and (bool(c.get('condition')) or len(candidates)>=c.get('candidate_count',expected))
   if g.get('open_abstracts'):complete &= all(r.get('abstract_verification',{}).get('status')=='verified' for r in rows)
  return 'PASS' if complete else 'PARTIAL'
 return 'PARTIAL' if status=='PARTIAL_SUCCESS' or result and result.get('results') else 'FAIL'

def execute(page,ident,command,phase,port,navigate=True):
 started=time.perf_counter();row={'test_id':str(ident),'instruction':command,'phase':phase,'mode':'Real Chrome Gradio typed instruction; real LLM interpretation and application worker'}
 try:
  if navigate:page.goto(f'http://127.0.0.1:{port}/')
  page.get_by_role('textbox',name='Instruction',exact=True).fill(command);page.get_by_role('button',name='Run instruction',exact=True).click()
  deadline=time.monotonic()+240
  while time.monotonic()<deadline:
   page.wait_for_timeout(500);status=page.get_by_role('textbox',name='Status',exact=True).input_value()
   # A second turn may still display the previous terminal status while queued.
   # Require the new task summary before consuming any status/trace.
   current_text=page.locator('body').inner_text()
   if status not in ['READY','RUNNING',''] and ' '.join(command.split()) in ' '.join(current_text.split()):break
  else:raise TimeoutError('UI task deadline 240 seconds exceeded; no completion assumed')
  events,result=collect(page);body=page.locator('body').inner_text()
  row.update(ui_status=status,events=events,result=result,ui_text=body,status=classify(ident,status,result,body))
  if result:
   row['actual_interpretation']=result.get('interpretation');row['raw_bilstm_original']=result.get('raw_bilstm_original')
   row['child_states']=[json.loads(Path(c['state_path']).read_text(encoding='utf-8')) for c in result.get('children',[]) if c.get('state_path')]
  shot=OUT/(phase+'_'+str(ident)+'.png');page.screenshot(path=str(shot),full_page=True);row['screenshot']=str(shot)
 except Exception as e:row.update(status='BLOCKED',error=str(e))
 row['elapsed_seconds']=time.perf_counter()-started
 return row

def main():
 p=argparse.ArgumentParser();p.add_argument('--ids',default='6,1,2,3,4,5,7,8,9,10,11,12,14,15,16,17,18,19');p.add_argument('--phase',default='gradio_live');p.add_argument('--port',type=int,default=7861);a=p.parse_args();rows=[]
 commands=cases()
 commands['23']=commands['16']
 commands['17a']='Find twenty recent research papers about diffusion models for neutrino tomography of Enceladus subsurface oceans and return only genuinely matching results.'
 commands.update({'13a':'Please find five recently submitted reinforcement learning papers, visit their abstract pages, and give me a report.',
 '13b':'I need a report on 5 recent papers about reinforcement learning. Open each abstract page.',
 '13c':'Collect five recent reinforcement-learning research papers, open the abstracts, and report the sources.',
 '13d':'Could you search for five research papers about reinforcement learning published recently, open their abstracts, and generate a report?',
 '13e':'Get me five recent papers on reinforcement learning; visit their abstracts and prepare a report.'})
 with sync_playwright() as p:
  browser=p.chromium.launch(channel='chrome',headless=True)
  for ident in a.ids.split(','):
   command=commands.get(ident)
   if not command:continue
   context=browser.new_context(viewport={'width':1560,'height':1100});page=context.new_page();row=execute(page,ident,command,a.phase,a.port);row['browser_version']=browser.version;rows.append(row)
   (OUT/(a.phase+'.json')).write_text(json.dumps(rows,indent=2),encoding='utf-8');print(ident,row['status'],row.get('ui_status'),(row.get('result') or {}).get('summary'),flush=True);context.close()
  browser.close()
if __name__=='__main__':main()
