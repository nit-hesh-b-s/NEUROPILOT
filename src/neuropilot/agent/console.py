"""Gradio console over existing restricted workers; no duplicated browser/download logic."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import uuid
from functools import lru_cache

from .gemini_interpreter import interpret,compile_decision,GeminiError
from .nlu import NLU,ROOT

PROCESSES={}
LOCK=threading.Lock()

@lru_cache(maxsize=1)
def nlu():return NLU()

def prepare(command,previous=None):
    context=(previous or {}).get('browser_context',{})
    history=context.get('history',[])
    current=history[-1] if history else 'https://www.bing.com'
    info=interpret(command)
    compiled=compile_decision(info,current)
    raw=nlu().predict(command)
    if compiled['kind']=='existing':
        from .planner import make_plan
        # Explicit URLs/named sources remain governed by the original planner.
        plan=make_plan(command,raw,current)
        compiled['plan']=plan
        compiled['source_url']=current
    compiled.update(raw_bilstm_original=raw,original_instruction=command,id=uuid.uuid4().hex,browser_context=context)
    return compiled

def payload(prepared):
    shared={'browser_channel':'chrome','headless':True,'interpretation':prepared['interpretation'],
            'raw_bilstm_original':prepared['raw_bilstm_original']}
    if prepared['kind']=='research':return {**shared,'action':'research_start','plan':prepared['plan']}
    if prepared['kind']=='discovery':return {**shared,'action':'discovery_start','goal':prepared['goal']}
    context=prepared.get('browser_context',{})
    history=context.get('history',[])
    back=prepared.get('plan',{}).get('intent')=='NAVIGATE_BACK'
    return {**shared,'command':prepared['original_instruction'],'current_url':prepared['source_url'],
        'start_urls':history[-2:] if back else history[-1:],'viewport_state':context.get('viewport_state')}


def retain_context(completed,previous):
    """Restore URL/scroll state between restricted workers, as the fallback app does.

    Cookies and authenticated browser sessions are deliberately not copied.
    """
    context=dict(previous.get('browser_context',{}))
    history=list(context.get('history',[]))
    url=completed.get('final_url')
    if url and completed.get('status') in ['success','confirmation_required']:
        if completed.get('plan',{}).get('intent')=='NAVIGATE_BACK' and len(history)>1:history.pop()
        elif not history or url!=history[-1]:history.append(url)
        context.update(history=history,viewport_state=completed.get('viewport_state'))
    completed['browser_context']=context
    return completed

def worker(request,session):
    folder=ROOT/'artifacts/console_requests';folder.mkdir(parents=True,exist_ok=True)
    ident=uuid.uuid4().hex;source=folder/(ident+'.json');target=folder/(ident+'.result.json')
    source.write_text(json.dumps({**request,'result_path':str(target)}),encoding='utf-8')
    process=subprocess.Popen([sys.executable,'-u',str(ROOT/'scripts/run_agent_command.py'),'--request',str(source)],
        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',env={**os.environ,'PYTHONIOENCODING':'utf-8'})
    with LOCK:PROCESSES[session]=process
    try:
        for line in process.stdout:
            try:event=json.loads(line)
            except ValueError:continue
            if 'event' in event:yield event,None
        process.wait()
        if process.returncode:raise ValueError('Worker stopped or failed; inspect the recorded run. No completion is assumed.')
        if not target.exists():raise ValueError('Worker returned no verified result.')
        yield {'event':'worker_completed'},json.loads(target.read_text(encoding='utf-8'))
    finally:
        if process.poll() is None:process.terminate()
        with LOCK:PROCESSES.pop(session,None)

def stop(session):
    with LOCK:process=PROCESSES.get(session)
    if process and process.poll() is None:process.terminate()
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
    import pandas as pd
    css='.gradio-container{background:#090e17!important;color:#dbeafe} .block{border-color:#1e3a50!important} button.primary{background:#0891b2!important} footer{display:none!important}'
    theme=gr.themes.Base(primary_hue='cyan',neutral_hue='slate').set(
        body_background_fill='#090e17',body_text_color='#dbeafe',body_text_color_subdued='#aabbd0',
        background_fill_primary='#111c2b',background_fill_secondary='#19283b',
        block_background_fill='#111c2b',block_label_background_fill='#111c2b',
        block_label_text_color='#dbeafe',block_title_text_color='#dbeafe',
        input_background_fill='#19283b',table_text_color='#dbeafe',
        table_even_background_fill='#111c2b',table_odd_background_fill='#19283b')
    with gr.Blocks(title='NeuroPilot',theme=theme,css=css) as app:
        gr.Markdown('# NeuroPilot\nDescribe your goal. Gemini interprets; restricted browser workers execute. Every download needs your approval.')
        session=gr.State();prepared=gr.State();result=gr.State({})
        command=gr.Textbox(label='Instruction',lines=3)
        with gr.Row():preview=gr.Button('Understand and preview',variant='primary');execute=gr.Button('Execute validated plan');halt=gr.Button('Stop')
        status=gr.Textbox(label='Status',interactive=False)
        with gr.Accordion('Voice instruction',open=False):
            audio=gr.Audio(sources=['microphone','upload'],type='filepath',label='Record or upload audio')
            transcribe=gr.Button('Transcribe locally into editable instruction')
        with gr.Row():
            with gr.Column():plan=gr.JSON(label='Goal and validated plan');log=gr.Textbox(label='Actual execution events',lines=8)
            with gr.Column():image=gr.Image(label='Actual browser screenshot',type='filepath')
        table=gr.Dataframe(label='Actual source results',interactive=False)
        files=gr.Dropdown(label='Pending file decisions',choices=[])
        target=gr.Textbox(label='Exact target awaiting your approval',interactive=False,lines=3)
        with gr.Row():approve=gr.Button('Approve this exact file');reject=gr.Button('Reject this file')
        downloads=gr.Files(label='Actual CSV/JSON reports')
        with gr.Accordion('Resume a recorded research collection',open=False):
            recent=sorted((ROOT/'artifacts/research_collections').glob('*/state.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:20]
            saved=gr.Dropdown(label='Recorded collection ID',choices=[p.parent.name for p in recent])
            restore=gr.Button('Load recorded collection')
        with gr.Accordion('Real model metrics and limitations',open=False):
            gr.Markdown('BiLSTM remains the original lightweight model. Qwen fine-tuning and clean-label YOLO retraining are pending; no promotion is claimed.')
            metrics=gr.JSON(value={name:json.loads(p.read_text(encoding='utf-8')) for name,p in {
                'bilstm_validation':ROOT/'artifacts/phase2/bilstm_s2/evaluation_val.json',
                'yolo_validation':ROOT/'artifacts/phase2/yolo_pre_v1/evaluation_val/metrics.json'}.items() if p.exists()})
        app.load(lambda:uuid.uuid4().hex,outputs=session)
        def preview_fn(text,previous):
            try:p=prepare(text,previous);return p,p,'Plan prepared. Review it before execution.'
            except Exception as exc:return None,None,str(exc)
        preview.click(preview_fn,[command,result],[prepared,plan,status],api_name=False)
        def run_fn(text,p,session,result,choice=None,approved=None):
            history=[]
            try:
                if approved is None:
                    if not p or p['original_instruction']!=text:raise ValueError('Instruction changed or missing preview. Preview again.')
                    if p.get('execution_started'):raise ValueError('This preview was already executed. Preview again for a new run.')
                    if result.get('status') in ['AWAITING_APPROVAL','confirmation_required'] and file_options(result):raise ValueError('Approve or reject the pending files before starting another task.')
                    p['execution_started']=True
                    request=payload(p)
                    result={'browser_context':result.get('browser_context',{})}
                else:request=approval_payload(result,choice,approved)
                if approved is False and request['action']=='approve_download':
                    result={**result,'pending_download':None,'status':'cancelled'}
                    rows,exports,shot=display(result)
                    yield result,pd.DataFrame(rows),gr.update(choices=[],value=None),exports,shot,'Download rejected; no file requested.','cancelled'
                    return
                for event,completed in worker(request,session):
                    history.append(event['event'])
                    if completed is not None:result=retain_context(completed,result)
                    rows,exports,shot=display(result)
                    yield result,pd.DataFrame(rows),gr.update(choices=file_options(result),value=None),exports,shot,'\n'.join(history[-30:]),result.get('status','RUNNING')
            except Exception as exc:
                rows,exports,shot=display(result)
                yield result,pd.DataFrame(rows),gr.update(choices=file_options(result),value=None),exports,shot,'\n'.join(history),str(exc)
        outputs=[result,table,files,downloads,image,log,status]
        event=execute.click(run_fn,[command,prepared,session,result],outputs,api_name=False,concurrency_id='browser',concurrency_limit=1)
        def approve_fn(t,p,s,r,c):yield from run_fn(t,p,s,r,c,True)
        def reject_fn(t,p,s,r,c):yield from run_fn(t,p,s,r,c,False)
        aevent=approve.click(approve_fn,[command,prepared,session,result,files],outputs,api_name=False,concurrency_id='browser',concurrency_limit=1)
        revent=reject.click(reject_fn,[command,prepared,session,result,files],outputs,api_name=False,concurrency_id='browser',concurrency_limit=1)
        halt.click(stop,session,status,cancels=[event,aevent,revent],queue=False,api_name=False)
        files.change(target_text,[result,files],target,api_name=False)
        def restore_fn(ident):
            from .research_runner import load_state
            if not ident:raise gr.Error('Choose a recorded collection first.')
            state=load_state(ROOT/'artifacts/research_collections'/ident/'state.json')
            rows,exports,shot=display(state)
            return state,pd.DataFrame(rows),gr.update(choices=file_options(state),value=None),exports,shot,'Loaded actual recorded run; no new browser action executed.',state['status']
        restore.click(restore_fn,saved,outputs,api_name=False)
        def transcribe_fn(path):
            from .voice import SpeechRecognizer
            if not path:raise gr.Error('Record or upload audio first.')
            return SpeechRecognizer().transcribe(Path(path).read_bytes())['text']
        transcribe.click(transcribe_fn,audio,command,api_name=False)
    return app

if __name__=='__main__':
    build_app().queue().launch(server_name='127.0.0.1',server_port=int(os.environ.get('NEUROPILOT_PORT','7860')),share=False)
