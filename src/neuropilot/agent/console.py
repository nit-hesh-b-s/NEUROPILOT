"""Gradio console over existing restricted workers; no duplicated browser/download logic."""
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import threading
import uuid
from functools import lru_cache

from .gemini_interpreter import interpret,compile_decision,GeminiError,configured
from .nlu import NLU,ROOT

PROCESSES={}
LOCK=threading.Lock()
BUSY=set()

@lru_cache(maxsize=1)
def nlu():return NLU()

def prepare(command,previous=None):
    context=(previous or {}).get('browser_context',{})
    history=context.get('history',[])
    current=history[-1] if history else 'https://www.bing.com'
    raw=nlu().predict(command)
    from .browser_sequence import browser_sequence
    sequence=browser_sequence(command,current)
    followup=re.fullmatch(r'\s*(?:go|navigate) back(?: to the previous page)? and continue searching for related (results|[^\n\r.]{1,200})\.?\s*',command,re.I)
    if followup:
        query=context.get('last_query')
        if not query or len(history)<2:raise GeminiError('A previous page and search topic are required to continue. Please specify the topic.')
        explicit=followup[1].strip()
        if explicit.lower()!='results':query=explicit
        canonical='Go back to the previous page and search for '+query
        from .planner import make_plan
        info={'provider':'Deterministic continuation of actual browser context','original_instruction':command,'execution_command':canonical,'download_approval_granted':False}
        compiled={'kind':'existing','interpretation':info,'execution_command':canonical,'plan':make_plan(canonical,raw,current),'source_url':current}
    elif sequence and sequence['steps'][0]['action']=='navigate':
        info={'provider':'Validated explicit URL/section grammar','original_instruction':command,'download_approval_granted':False}
        compiled={'kind':'existing','interpretation':info}
    elif configured():
        info=interpret(command)
        try:compiled=compile_decision(info,current)
        except ValueError as exc:
            from .trace import Trace
            trace=Trace(ROOT/'artifacts/interpretation_failures');trace.emit('interpretation_rejected',interpretation=info,raw_bilstm_original=raw,error=str(exc))
            error=GeminiError(str(exc)+' Diagnostic trace: '+str(trace.path));error.interpretation=info;error.trace_path=str(trace.path);raise error from None
    else:
        # Keep ordinary browser commands usable, but never pretend a complex
        # request was interpreted by Gemini when no credential is configured.
        from .planner import make_plan
        try:make_plan(command,raw,current)
        except (ValueError,RuntimeError):
            raise GeminiError('LLM is not configured for complex instructions. Run scripts/start_llm.py and enter the key at its hidden prompt.') from None
        info={'provider':'Existing BiLSTM/restricted planner fallback','original_instruction':command,
              'reason':'LLM key not configured; supported browser command only','fine_tuned_by_neuropilot':False}
        compiled={'kind':'existing','interpretation':info}
    if compiled['kind']=='existing':
        from .planner import make_plan
        # Explicit URLs/named sources remain governed by the original planner.
        plan=make_plan(compiled.get('execution_command',command),raw,current)
        compiled['plan']=plan
        compiled['source_url']=current
    compiled.update(raw_bilstm_original=raw,original_instruction=command,id=uuid.uuid4().hex,browser_context=context)
    return compiled

def payload(prepared):
    shared={'browser_channel':'chrome','headless':True,'interpretation':prepared['interpretation'],
            'raw_bilstm_original':prepared['raw_bilstm_original']}
    if prepared['kind'] in ['research','discovery','combined']:return {**shared,'action':'collection_start','prepared':prepared}
    context=prepared.get('browser_context',{})
    history=context.get('history',[])
    back=prepared.get('plan',{}).get('intent')=='NAVIGATE_BACK' or next(iter(prepared.get('plan',{}).get('steps',[])),{}).get('action')=='back'
    explicit_navigation=next(iter(prepared.get('plan',{}).get('steps',[])),{}).get('action')=='navigate'
    return {**shared,'command':prepared.get('execution_command',prepared['original_instruction']),'current_url':None if explicit_navigation else prepared['source_url'],
        'start_urls':[] if explicit_navigation else history[-2:] if back else history[-1:],'viewport_state':context.get('viewport_state')}


def retain_context(completed,previous):
    """Restore URL/scroll state between restricted workers, as the fallback app does.

    Cookies and authenticated browser sessions are deliberately not copied.
    """
    context=dict(previous.get('browser_context',{}))
    history=list(context.get('history',[]))
    url=completed.get('final_url')
    if url and completed.get('status','').upper() in ['SUCCESS','CONFIRMATION_REQUIRED','PARTIAL_SUCCESS','AWAITING_APPROVAL']:
        plan=completed.get('plan') or {}
        is_back=plan.get('intent')=='NAVIGATE_BACK' or next(iter(plan.get('steps',[])),{}).get('action')=='back'
        if is_back and len(history)>1:history.pop()
        if plan.get('intent')!='NAVIGATE_BACK':
            for visited in completed.get('navigation_history') or [url]:
                if not history or visited!=history[-1]:history.append(visited)
        query=next((step['query'] for step in reversed((completed.get('plan') or {}).get('steps',[])) if step.get('action')=='search'),None)
        query=query or (completed.get('interpretation') or {}).get('decision',{}).get('topic')
        if query:context['last_query']=query
        context.update(history=history,viewport_state=completed.get('viewport_state'))
    completed['browser_context']=context
    return completed

def worker(request,session):
    folder=ROOT/'artifacts/console_requests';folder.mkdir(parents=True,exist_ok=True)
    ident=uuid.uuid4().hex;source=folder/(ident+'.json');target=folder/(ident+'.result.json')
    diagnostic=folder/(ident+'.worker.log')
    source.write_text(json.dumps({**request,'result_path':str(target)}),encoding='utf-8')
    process=subprocess.Popen([sys.executable,'-u',str(ROOT/'scripts/run_agent_command.py'),'--request',str(source)],
        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',env={**os.environ,'PYTHONIOENCODING':'utf-8','NEUROPILOT_BROWSER_SESSION':session})
    with LOCK:PROCESSES[session]=process
    try:
        with diagnostic.open('w',encoding='utf-8') as log:
            for line in process.stdout:
                log.write(line);log.flush()
                try:event=json.loads(line)
                except ValueError:continue
                if 'event' in event:yield event,None
        process.wait()
        if process.returncode:raise ValueError('Worker stopped or failed. Diagnostic log: '+str(diagnostic)+'. No completion is assumed.')
        if not target.exists():raise ValueError('Worker returned no verified result.')
        yield {'event':'worker_completed'},json.loads(target.read_text(encoding='utf-8'))
    finally:
        if process.poll() is None:terminate_worker(process)
        with LOCK:PROCESSES.pop(session,None)

def terminate_worker(process):
    """Stop only this registered worker and its browser descendants."""
    import psutil
    try:
        parent=psutil.Process(process.pid)
        children=parent.children(recursive=True)
        parent.terminate()
        for child in children:
            try:child.terminate()
            except psutil.NoSuchProcess:pass
        _,alive=psutil.wait_procs([parent]+children,timeout=2)
        for child in alive:
            try:child.kill()
            except psutil.NoSuchProcess:pass
    except psutil.NoSuchProcess:pass

def stop(session):
    with LOCK:process=PROCESSES.get(session)
    if process and process.poll() is None:terminate_worker(process)
    return 'Stop requested. Completed browser actions and saved files cannot be undone; check the recorded result before retrying.'

def file_options(result):
    if result.get('pending_download'):return [('current_pdf | '+result['pending_download']['url'],'current_pdf')]
    if 'papers' in result:
        return [(p['arxiv_id']+' | '+p['title'],p['arxiv_id']) for p in result['papers'] if p.get('approval_status')=='pending']
    return [(f['id']+' | '+f['title'],f['id']) for f in result.get('files',[]) if f.get('approval_status')=='available']

def approval_payload(result,file_id,approved):
    if result.get('pending_download'):
        if file_id!='current_pdf':raise ValueError('This file is not awaiting a decision.')
        return {'action':'approve_download','pending':result['pending_download'],'user_confirmed':approved}
    if 'papers' in result:
        p=next((p for p in result['papers'] if p['arxiv_id']==file_id and p.get('approval_status')=='pending'),None)
        if not p:raise ValueError('This file is not awaiting a decision.')
        pending=p['pending']
        return {'action':'research_decide','state_path':result['state_path'],'paper_id':file_id,'url':pending['url'],
            'folder':pending['folder'],'approved':approved,'user_confirmed':approved}
    f=next((f for f in result.get('files',[]) if f['id']==file_id and f.get('approval_status')=='available'),None)
    if not f:raise ValueError('This file is not awaiting a decision.')
    return {'action':'discovery_decide','state_path':result['state_path'],'file_id':file_id,'url':f['url'],
        'destination':f['destination'],'approved':approved,'user_confirmed':approved}

def target_text(result,file_id):
    try:
        request=approval_payload(result,file_id,False)
        if request['action']=='approve_download':return 'URL: '+request['pending']['url']+'\nDestination folder: '+request['pending']['folder']
        return 'URL: '+request['url']+'\nDestination: '+request.get('destination',request.get('folder',''))
    except (ValueError,TypeError):return 'Choose a pending file. No download is approved by this selection.'

def display(result):
    records=result.get('papers',result.get('results',[]))
    table=[{'title':r.get('title'),'url':r.get('abstract_url',r.get('url')),'description':r.get('abstract',r.get('snippet',''))[:600],
        'README':r.get('readme_url'),'GitHub stars':r.get('stars'),'formats':', '.join(r.get('file_formats',[])),
        'status':r.get('download_status',r.get('inspection',{}).get('status','source metadata'))} for r in records]
    exports=[v for v in result.get('reports',{}).values() if isinstance(v,str) and Path(v).is_file() and Path(v).suffix in ['.csv','.json']]
    images=list(result.get('screenshots',[]))
    for p in result.get('papers',[]):
        image=p.get('abstract_verification',{}).get('screenshot_path')
        if image:images.append(image)
    for row in result.get('results',[]):
        image=row.get('inspection',{}).get('screenshot_path')
        if image:images.append(image)
    return table,exports,images[-1] if images else None

def build_app():
    import gradio as gr
    from . import presentation as view
    from .collection_workflow import pending_targets,load as load_collection
    css=".gradio-container{max-width:1600px!important} footer{display:none!important} .prose{overflow-wrap:anywhere} table{table-layout:auto}"
    theme=gr.themes.Base(primary_hue='cyan',neutral_hue='slate').set(
        body_background_fill='#090e17',body_text_color='#dbeafe',body_text_color_subdued='#aabbd0',
        background_fill_primary='#111c2b',background_fill_secondary='#19283b',
        block_background_fill='#111c2b',block_label_background_fill='#111c2b',
        block_label_text_color='#dbeafe',block_title_text_color='#dbeafe',
        input_background_fill='#19283b',table_text_color='#dbeafe',
        table_even_background_fill='#111c2b',table_odd_background_fill='#19283b')
    with gr.Blocks(title='NeuroPilot',theme=theme,css=css) as app:
        gr.Markdown('# NeuroPilot\nEnter one instruction. Searches and page inspections run automatically; approve exact file targets once as a batch.')
        if not configured():gr.Markdown('**LLM key is not configured in this process.** Simple trained browser commands and saved collections work. For complex requests, use the secure LLM launcher; never paste the key into an instruction.')
        session=gr.State();prepared=gr.State();result=gr.State({});snapshot=gr.State([])
        command=gr.Textbox(label='Instruction',lines=3,placeholder='Find five recent CNN papers, select three, open their abstracts, and prepare their PDFs for approval.')
        with gr.Row():
            execute=gr.Button('Run instruction',variant='primary');halt=gr.Button('Stop')
        status=gr.Textbox(label='Status',value='READY',interactive=False)
        with gr.Accordion('Voice instruction',open=False):
            audio=gr.Audio(sources=['microphone','upload'],type='filepath',label='Record or upload audio')
            transcribe=gr.Button('Transcribe into editable instruction')
            gr.Markdown('Review or correct the transcript, then Run instruction. Microphone access is controlled by Chrome.')
        task=gr.Markdown(view.summary({}))
        progress=gr.Markdown(view.progress_text([]))
        gr.Markdown('### Search results')
        table=gr.Dataframe(headers=['#','Title','Source','Date / metadata','Relevance','Source link','README / documentation','Description / abstract'],
            datatype=['number','str','str','str','str','str','str','str'],label='Actual source results',interactive=False,wrap=True,max_height=420)
        final=gr.Markdown(view.final_text({}))
        gr.Markdown('### Download manager\nSelect files below. Approval covers only the exact displayed URLs, destinations and size limits. No downloaded content is executed.')
        filetable=gr.Dataframe(headers=['Result #','Selected result','Filename','Format','Exact source URL','Exact destination','Approval','Download status','Issue'],
            label='Exact download targets',interactive=False,wrap=True,max_height=300)
        choices=gr.CheckboxGroup(label='Selected files for this batch',choices=[])
        with gr.Row():approve=gr.Button('Approve selected batch',variant='primary',interactive=False);reject=gr.Button('Reject selected batch',interactive=False)
        sourcefiles=gr.Files(label='Downloaded source files — datasets and documents',interactive=False)
        downloads=gr.Files(label='Reports only — CSV, JSON and execution trace',interactive=False)
        with gr.Accordion('Technical plan and execution details',open=False):
            plan=gr.JSON(label='Validated plan and raw model provenance')
            log=gr.Textbox(label='Recorded worker events',lines=10,interactive=False)
        with gr.Accordion('Resume a saved collection',open=False):
            saved=gr.Textbox(label='Collection ID',placeholder='32-character ID from a saved collection report')
            restore=gr.Button('Load saved collection')
        with gr.Accordion('Instruction rules and model metrics',open=False):
            gr.Markdown('Specify topic, resource types, quantities and optional dates/file formats. Paper dates use initial arXiv submissions; recent defaults to 12 months. Find and select quantities may differ. Mixed papers/datasets are supported. Missing files or blocked sites are reported honestly. Purchases, messaging, uploads, arbitrary code and authentication bypass are unsupported. BiLSTM predictions remain separate from LLM plans. Existing YOLO is provisional; no model promotion is claimed.')
            gr.JSON(value={name:json.loads(p.read_text(encoding='utf-8')) for name,p in {
                'bilstm_validation':ROOT/'artifacts/phase2/bilstm_s2/evaluation_val.json',
                'yolo_validation':ROOT/'artifacts/phase2/yolo_pre_v1/evaluation_val/metrics.json'}.items() if p.exists()})
        app.load(lambda:uuid.uuid4().hex,outputs=session)
        outputs=[result,prepared,snapshot,task,progress,table,filetable,choices,downloads,sourcefiles,final,plan,log,status,approve,reject]
        def render(r,p,events,override=None):
            targets=pending_targets(r) if r.get('children') is not None else []
            if r.get('pending_download'):
                pending=r['pending_download']
                targets=[{'id':'current_pdf','url':pending['url'],'destination':pending['destination'],'max_bytes':pending.get('max_bytes',50*1024**2)}]
                r['files']=[{**targets[0],'title':Path(pending['destination']).name,'extension':'.pdf','approval_status':'pending','download_status':'pending'}]
            opts=[(Path(t['destination']).name+' | '+t['url']+' | limit '+str(t['max_bytes'])+' bytes',t['id']) for t in targets]
            return (r,p,targets,view.summary(r,p),view.progress_text(events),view.result_rows(r),view.file_rows(r),
                    gr.update(choices=opts,value=[t['id'] for t in targets]),view.exports(r),view.source_downloads(r),
                    view.final_text(r),p,'\n'.join(json.dumps(e,default=str) for e in events[-40:]),override or r.get('status','RUNNING'),gr.update(interactive=bool(opts)),gr.update(interactive=bool(opts)))
        def run_fn(text,p,s,r,targets=None,selected=None,decision=None):
            events=[]
            with LOCK:
                if s in BUSY:
                    yield render(r,p,events,'A task is already running in this session.');return
                BUSY.add(s)
            try:
                if decision is None:
                    r={'status':'RUNNING','original_instruction':text,'browser_context':r.get('browser_context',{})}
                    events.append({'event':'interpreting_instruction'})
                    yield render(r,p,events)
                    p=prepare(text,r)
                    events.append({'event':'validated_plan_ready'})
                    yield render(r,p,events)
                    request=payload(p)
                else:
                    chosen=[t for t in (targets or []) if t['id'] in (selected or [])]
                    if not chosen:raise ValueError('Select at least one pending file.')
                    if r.get('pending_download'):
                        pending=r['pending_download']
                        if chosen!=[{'id':'current_pdf','url':pending['url'],'destination':pending['destination'],'max_bytes':pending.get('max_bytes',50*1024**2)}]:
                            raise ValueError('The pending PDF target changed; review it again.')
                        if not decision:
                            r={**r,'pending_download':None,'status':'PARTIAL_SUCCESS','files':[{**f,'approval_status':'cancelled','download_status':'cancelled'} for f in r['files']]}
                            yield render(r,p,events);return
                        request={'action':'approve_download','pending':{**pending,'stream_download':True},'user_confirmed':True}
                    else:
                        request={'action':'collection_batch','state_path':r['state_path'],'targets':chosen,
                                 'approved':decision,'user_confirmed':decision}
                for event,completed in worker(request,s):
                    events.append(event)
                    if completed is not None:
                        if request.get('action')=='approve_download':
                            completed={**r,'pending_download':None,'status':completed['status'],'files':[
                                {**f,'approval_status':'approved','download_status':'verified','file_path':completed['file_path']} for f in r['files']]}
                        r=retain_context(completed,r)
                    elif event.get('collection_state_path'):
                        # Path is validated by collection loader before reading progress.
                        r=retain_context(load_collection(event['collection_state_path']),r)
                        r['status']='RUNNING'
                    yield render(r,p,events)
            except Exception as exc:
                r={**r,'status':'PARTIAL_SUCCESS' if view.records(r) else 'FAILED','error':str(exc)}
                if getattr(exc,'trace_path',None):r['trace_path']=exc.trace_path
                if getattr(exc,'interpretation',None):r['interpretation']=exc.interpretation
                yield render(r,None,events)
            finally:
                with LOCK:BUSY.discard(s)
        event=execute.click(run_fn,[command,prepared,session,result],outputs,api_name=False,concurrency_id='browser',concurrency_limit=1)
        def approve_fn(t,p,s,r,snap,selected):yield from run_fn(t,p,s,r,snap,selected,True)
        def reject_fn(t,p,s,r,snap,selected):yield from run_fn(t,p,s,r,snap,selected,False)
        aevent=approve.click(approve_fn,[command,prepared,session,result,snapshot,choices],outputs,api_name=False,concurrency_id='browser',concurrency_limit=1)
        revent=reject.click(reject_fn,[command,prepared,session,result,snapshot,choices],outputs,api_name=False,concurrency_id='browser',concurrency_limit=1)
        halt.click(stop,session,status,cancels=[event,aevent,revent],queue=False,api_name=False)
        def restore_fn(ident):
            try:
                from .collection_workflow import refresh
                r=refresh(load_collection(ROOT/'artifacts/collections'/ident/'state.json'))
            except Exception as exc:raise gr.Error(str(exc))
            return render(r,None,[{'event':'loaded_recorded_collection_no_new_execution'}])
        restore.click(restore_fn,saved,outputs,api_name=False)
        def transcribe_fn(path):
            from .voice import SpeechRecognizer
            if not path:raise gr.Error('Record or upload audio first.')
            return SpeechRecognizer().transcribe(Path(path).read_bytes())['text']
        transcribe.click(transcribe_fn,audio,command,api_name=False)
    return app

if __name__=='__main__':
    build_app().queue().launch(server_name='127.0.0.1',server_port=int(os.environ.get('NEUROPILOT_PORT','7860')),share=False)
