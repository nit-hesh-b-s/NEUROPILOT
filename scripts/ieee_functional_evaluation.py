"""Reproducible current Chrome evidence; no external download authorization inferred.

app: actual React instruction-to-result tests, needs the user's key-bearing server.
sources: test-authored structured inputs through actual live source/browser workers,
         explicitly NOT an LLM interpretation evaluation.
local: isolated fictional batch, corrupt/missing files and navigation failures.
vision: real detector and mouse interactions on a new controlled page.
"""
import argparse,json,sys,time,uuid,hashlib
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from neuropilot.agent import console,collection_workflow as cw,gemini_interpreter as llm
from neuropilot.agent.nlu import NLU
OUT=ROOT/'reports/IEEE_LaTeX_Final/evidence'
SHOTS=OUT.parent/'screenshots'
CASES={
 'research':'Find five recent research papers about convolutional neural networks for medical image classification, select the three most relevant papers, open their abstracts, and prepare their PDFs for download.',
 'dataset':'Find three publicly available sentiment-analysis datasets, compare their file formats, sizes and descriptions, select the most suitable dataset for text classification, and prepare its files for download.',
 'repository':'Find five Python GitHub repositories for browser automation, compare their descriptions and popularity, and give me the three most relevant repositories with documentation links.',
 'combined':'Find recent research papers and public datasets related to image classification, select three useful papers and two datasets, open the relevant pages, and generate a combined report.',
 'documentation':'Find the official Python documentation for asynchronous programming, identify the most relevant asyncio reference sections, open them, and locate downloadable documentation if available.',
 'conversational':"I'm developing a deep-learning project involving recurrent neural networks. Find useful recent research papers and datasets, prioritize reliable sources, and prepare a collection of relevant material.",
 'phrasing1':'Find two recent papers about transformer architectures, open their abstracts, and create a report without downloading files.',
 'phrasing2':'Could you collect 2 recent research papers on transformer architectures, visit their abstract pages and report the results? Do not download files.',
 'phrasing3':'I need a pair of recent transformer architecture papers. Open their abstracts and give me a report only.',
 'phrasing4':'Please search for two research papers about transformer architectures published recently, open the abstracts, and report them without downloading PDFs.',
 'phrasing5':'Collect two recent transformer-architecture research papers, visit their abstracts and prepare a report; no downloads.',
 'auto_research':'Find one recent paper about image classification and open its abstract.',
 'auto_dataset':'Find one public sentiment analysis dataset and show its metadata.',
 'auto_documentation':'Find official Python asyncio documentation and open the relevant reference page.'}

def save(path,obj):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj,indent=2,default=str),encoding='utf-8')
def record(name,result,prepared,events,seconds,mode):
    return {'test':name,'instruction':CASES.get(name,name),'mode':mode,'date':datetime.now(timezone.utc).isoformat(),
      'parsed_plan':prepared,'selected_sources':[t.get('source_url') for t in (prepared or {}).get('children',[prepared or {}])],
      'result':result,'events':events,'elapsed_seconds':seconds,'external_approvals_created':False}
def leaf(task='research',topic='CNN medical image classification',**changes):
    return {'task':task,'topic':topic,'count':3,'selection_count':3,'source':'auto','formats':['pdf'] if task=='research' else [],
      'download':False,'file_count':0,'open_abstracts':task=='research','report':True,'readme':task=='repository',
      'compare_files':task in ['dataset','repository'],'public_only':True,'date_type':'recent' if task=='research' else 'none',
      'date_value':'','recent_months':12,'unsupported_constraints':[],'message':'',**changes}
def compile_case(name):
    if name=='research':d=leaf(count=5,selection_count=3,download=True)
    elif name=='dataset':d=leaf('dataset','sentiment analysis',count=3,selection_count=1,download=True,file_count=1,formats=['csv','parquet','json','zip'])
    elif name=='repository':d=leaf('repository','Python browser automation',count=5,selection_count=3)
    elif name=='documentation':d=leaf('document','asyncio',count=3,selection_count=3,source='python_docs')
    elif name in ['combined','conversational']:
        topic='image classification' if name=='combined' else 'recurrent neural networks'
        d=leaf(task='combined',topic=topic,subtasks=[leaf(topic=topic),leaf('dataset',topic,count=2 if name=='combined' else 3,selection_count=2 if name=='combined' else 3)])
    else:raise ValueError(name)
    info={'provider':'Explicit test-authored structured input; NOT LLM output','original_instruction':CASES[name],'decision':d}
    p=llm.compile_decision(info,'https://www.bing.com');p['original_instruction']=CASES[name]
    p['raw_bilstm_original']=console.nlu().predict(CASES[name]);return p

def sources(args):
    rows=[]
    for name in ['research','dataset','repository','combined','documentation','conversational']:
        if args.case and name not in args.case:continue
        started=time.perf_counter();events=[];prepared=None
        try:
            prepared=compile_case(name);result=None
            for event,completed in console.worker(console.payload(prepared),uuid.uuid4().hex):
                events.append(event)
                if completed is not None:result=completed
            if result is None:raise ValueError('No worker result')
        except Exception as exc:result={'status':'FAILED','error':str(exc)}
        row=record(name,result,prepared,events,time.perf_counter()-started,'controlled structured input + live source/Chrome')
        rows.append(row);save(OUT/'current_sources.json',rows)
        print(name,result.get('status'),result.get('summary'),flush=True)

def app_checks(args):
    from playwright.sync_api import sync_playwright
    rows=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        for name,command in CASES.items():
            if args.case and name not in args.case:continue
            page=browser.new_page(viewport={'width':1600,'height':1100});started=time.perf_counter()
            try:
                page.goto(f'http://127.0.0.1:{args.port}/');page.get_by_text('Backend connected',exact=True).wait_for(timeout=15000)
                session=page.request.get(f'http://127.0.0.1:{args.port}/api/state').json()
                page.get_by_label('Instruction',exact=True).fill(command);page.get_by_role('button',name='Run instruction',exact=True).click()
                for _ in range(480):
                    state=page.request.get(f'http://127.0.0.1:{args.port}/api/state').json()
                    if not state['busy']:break
                    page.wait_for_timeout(500)
                else:raise TimeoutError('Task deadline exceeded; no completion assumed')
                row=record(name,state['result'],state['prepared'],state['events'],time.perf_counter()-started,'actual React typed instruction')
                row['llm_configured']=session['reasoning_configured'];row['browser']=browser.version
                if not session['reasoning_configured']:row['classification']='BLOCKED'
                page.wait_for_timeout(600);page.evaluate('scrollTo(0,0)');page.screenshot(path=str(SHOTS/(name+'_app.png')),full_page=True)
                row['screenshot']=str(SHOTS/(name+'_app.png'))
            except Exception as exc:row={'test':name,'instruction':command,'classification':'BLOCKED','error':str(exc),'elapsed_seconds':time.perf_counter()-started,'mode':'actual app unavailable'}
            rows.append(row);save(OUT/args.output,rows);print(name,row.get('classification',row.get('result',{}).get('status')),flush=True);page.close()
        browser.close()

def local(args):
    from neuropilot.agent.executor import AgentExecutor
    from pypdf import PdfReader
    info={'provider':'Explicit automated local fixture input; NOT LLM output',
        'original_instruction':'Fictional local three-PDF software test',
        'decision':leaf(topic='CNN-based image classification',count=3,selection_count=3,download=True)}
    prepared=llm.compile_decision(info,'http://127.0.0.1:8766')
    prepared['original_instruction']='Explicit fictional local three-PDF software test'
    prepared['interpretation']['original_instruction']=prepared['original_instruction']
    started=time.perf_counter();events=[];state=cw.start(prepared,NLU(),fixture=True,channel='chrome',on_event=events.append)
    before=cw.pending_targets(state);assert len(before)==3
    assert all(not Path(t['destination']).exists() for t in before)
    state=cw.batch_decide(state['state_path'],before,True,True,NLU(),on_event=events.append,
        confirmation_source='Automated controlled local-fixture test authorization, not a human approval')
    files=[]
    for target in before:
        p=Path(target['destination']);files.append({'url':target['url'],'path':str(p),'bytes':p.stat().st_size,
          'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'pages':len(PdfReader(p).pages),'scope':'fictional local fixture'})
    failures={}
    for name,url in [('unavailable','http://127.0.0.1:59999/'),('inaccessible','http://127.0.0.1:8766/missing_page_404')]:
        failures[name]=AgentExecutor(NLU(),browser_channel='chrome').run('Open '+url)
    ambiguous=AgentExecutor(NLU(),browser_channel='chrome').run('Download something')
    short=llm.compile_decision({**info,'decision':leaf(topic='quantum chemistry',count=5,selection_count=5,
        open_abstracts=False,download=False)},'http://127.0.0.1:8766')
    short['original_instruction']='Explicit fictional insufficient-results software test'
    failures['insufficient']=cw.start(short,NLU(),fixture=True,channel='chrome')
    # Corrupt/missing PDF behavior is exercised by retained targeted tests; no external URL authorization.
    result={'status':state['status'],'summary':state['summary'],'files':files,'state_path':state['state_path'],
      'trace_path':state['trace_path'],'failures':failures,'ambiguous':ambiguous,'events':events,'elapsed_seconds':time.perf_counter()-started}
    save(OUT/'current_local.json',result);print('local',state['status'],len(files),flush=True)

def vision(args):
    from playwright.sync_api import sync_playwright
    from neuropilot.agent.grounding import Grounder
    folder=OUT/'visual_grounding';folder.mkdir(parents=True,exist_ok=True)
    # New layout created for this evaluation; not added to any training corpus.
    html='''<!doctype html><html><head><title>Held-out visual grounding evaluation</title><style>
      body{font:20px Arial;margin:55px;background:#f6f3ef;color:#263448}h1{font-size:30px}.box{background:white;padding:30px;border:1px solid #bdc6cc;border-radius:12px;margin-bottom:35px}
      a,button{display:inline-block;padding:20px 28px;margin:16px;background:#285ea4;color:white;border-radius:8px;border:0}input{padding:18px;font-size:20px;width:450px}
      </style></head><body><h1>Held-out evaluation page - never used for training</h1><div class=box><label>Search documents <input type=search placeholder="Search documents" aria-label="Search documents"></label><button>Search</button></div>
      <div class=box><a href="http://127.0.0.1:8766/?visual=overview">Research overview</a><a href="http://127.0.0.1:8766/?visual=methods">Methods reference</a><button>Settings</button></div></body></html>'''
    (folder/'heldout.html').write_text(html,encoding='utf-8');results=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True);page=browser.new_page(viewport={'width':1440,'height':900})
        page.goto((folder/'heldout.html').resolve().as_uri())
        for target in ['Research overview','Nonexistent reference']:
            directory=folder/('overview' if target=='Research overview' else 'missing');directory.mkdir(exist_ok=True)
            r={'target':target,'mode':'forced YOLO + DOM hit-test, no DOM-first selection','training_membership':'new evaluation-only HTML'}
            try:
                choice=Grounder(dom_disabled=True).ground(page,'open_result',target,directory);r['choice']=choice
                # Grounder may return a low-relevance detected target; do NOT call that a successful requested match.
                if target.casefold() not in choice.get('text','').casefold():raise ValueError('Selected text does not match the requested target; evaluation click refused')
                page.mouse.click(*choice['point']);page.wait_for_url(choice['href'],timeout=10000);r.update(status='PASS',final_url=page.url)
            except Exception as exc:r.update(status='PARTIAL',error=str(exc),click_success_claimed=False)
            results.append(r)
            page.goto((folder/'heldout.html').resolve().as_uri())
        browser.close()
    save(OUT/'current_vision.json',results);print('vision',[r['status'] for r in results],flush=True)

def interface(args):
    from playwright.sync_api import sync_playwright
    from pypdf import PdfReader
    result={'scope':'Existing authorized external bytes exported through Chrome; no new external transfer. Synthetic voice, not physical microphone.'}
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page(viewport={'width':1600,'height':1100},accept_downloads=True)
        base=f'http://127.0.0.1:{args.port}'
        page.goto(base);page.get_by_text('Backend connected',exact=True).wait_for()
        page.get_by_role('button',name='Saved collections',exact=False).click()
        page.get_by_label('Collection ID',exact=True).fill('595564c031034e21b2304d2ef6ac06dd')
        page.get_by_role('button',name='Load saved collection',exact=True).click();page.wait_for_timeout(1000)
        page.get_by_role('button',name='Downloads',exact=False).click()
        state=page.request.get(base+'/api/state').json();result['files']=[]
        for f in [f for f in state['files'] if f['kind']=='source']:
            with page.expect_download() as info:page.locator('a.download-link').filter(has_text=f['name']).first.click()
            received=OUT/'chrome_received'/info.value.suggested_filename;received.parent.mkdir(exist_ok=True);info.value.save_as(received)
            source=next(Path(x['file_path']) for x in state['result']['files'] if Path(x.get('file_path','')).name==f['name'])
            result['files'].append({'name':f['name'],'bytes':received.stat().st_size,'pages':len(PdfReader(received).pages),
                'sha256':hashlib.sha256(received.read_bytes()).hexdigest(),'matches_retained_approved_bytes':received.read_bytes()==source.read_bytes()})
        page.evaluate('scrollTo(0,0)');page.screenshot(path=str(SHOTS/'verified_downloads.png'))
        page.get_by_role('button',name='Workspace',exact=False).click()
        page.get_by_text('Voice instruction',exact=False).first.click()
        page.get_by_label('Upload audio',exact=True).set_input_files(str(ROOT/'reports/react_frontend/synthetic_open_wikipedia.wav'))
        page.get_by_role('button',name='Transcribe into instruction').click()
        page.get_by_role('status').filter(has_text='Transcript added.').wait_for(timeout=60000)
        result['voice_recognized']=page.get_by_label('Instruction',exact=True).input_value()
        corrected='Open http://127.0.0.1:8766/'
        page.get_by_label('Instruction',exact=True).fill(corrected);page.get_by_role('button',name='Run instruction',exact=True).click()
        for _ in range(100):
            final=page.request.get(base+'/api/state').json()
            if not final['busy']:break
            page.wait_for_timeout(400)
        result.update(voice_corrected_instruction=corrected,voice_execution=final['result'],physical_microphone_verified=False)
        page.wait_for_timeout(800);page.evaluate('scrollTo(0,0)');page.screenshot(path=str(SHOTS/'voice_editable_execution.png'))
        browser.close()
    save(OUT/'current_interface.json',result);print('interface',len(result['files']),result['voice_execution'].get('status'),flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=['sources','app','local','vision','interface'],required=True);p.add_argument('--port',type=int,default=7867);p.add_argument('--case',action='append');p.add_argument('--output',default='current_app.json');args=p.parse_args()
    OUT.mkdir(parents=True,exist_ok=True);SHOTS.mkdir(parents=True,exist_ok=True)
    {'sources':sources,'app':app_checks,'local':local,'vision':vision,'interface':interface}[args.mode](args)
if __name__=='__main__':main()
