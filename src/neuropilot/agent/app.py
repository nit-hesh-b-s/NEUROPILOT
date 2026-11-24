"""Minimal Streamlit demo. Run: streamlit run src/neuropilot/agent/app.py."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from neuropilot.agent.nlu import NLU,ROOT
from neuropilot.agent.planner import make_plan,ClarificationNeeded,UnsupportedInstruction
from neuropilot.agent.executor import AgentExecutor,APPROVED_DOWNLOAD_ROOT
import streamlit as st
import json
import os
import subprocess
import uuid

st.set_page_config(page_title='NeuroPilot agent demo',layout='wide')
st.title('NeuroPilot — minimal browser agent')
st.caption('CPU inference · DOM/accessibility first · provisional-label models · explicit PDF confirmation')


@st.cache_resource
def get_nlu():
    return NLU()


def browser_worker(payload,on_event=None):
    folder=ROOT/'artifacts/agent_requests'
    folder.mkdir(parents=True,exist_ok=True)
    key=uuid.uuid4().hex
    request=folder/(key+'.json')
    target=folder/(key+'.result.json')
    payload['result_path']=str(target)
    request.write_text(json.dumps(payload),encoding='utf-8')
    env={**os.environ,'PYTHONIOENCODING':'utf-8'}
    process=subprocess.Popen([sys.executable,'-u',str(ROOT/'scripts/run_agent_command.py'),'--request',str(request)],
                             stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',env=env)
    output=[]
    for line in process.stdout:
        output.append(line.rstrip())
        try:
            row=json.loads(line)
        except ValueError:
            continue
        if on_event and 'event' in row:
            on_event(row)
    process.wait()
    if process.returncode or not target.exists():
        raise RuntimeError('Browser worker failed: '+'\n'.join(output[-12:]))
    return json.loads(target.read_text(encoding='utf-8'))


def show_result(result):
    st.subheader('Final status')
    st.write(result['status'])
    if result.get('reason'):
        st.info(result['reason'])
    a,b,c=st.columns(3)
    a.metric('Completed steps',result.get('steps',0))
    b.metric('Retries',result.get('retries',0))
    c.metric('Seconds',f'{result.get("elapsed_seconds",0):.2f}')
    methods=[r.get('grounding_method') for r in result.get('step_results',[])]
    st.write('Grounding methods:',', '.join(m for m in methods if m) or 'No grounded action')
    overlays=list(Path(result['trace_path']).parent.rglob('yolo_overlay.png'))
    if overlays:
        st.image(str(overlays[-1]),caption='Actual YOLO detections and confidence',use_container_width=True)
    elif result.get('screenshots'):
        st.image(result['screenshots'][-1],caption='Final browser screenshot; no YOLO was needed',use_container_width=True)
    st.write('Step log')
    st.json(result.get('step_results',[]))
    st.caption('Trace: '+result['trace_path'])
    st.download_button('Download run trace',Path(result['trace_path']).read_bytes(),
                       file_name='neuropilot-trace.jsonl',mime='application/jsonl')


demo,metrics=st.tabs(['Agent','Metrics'])
with demo:
    with st.sidebar:
        st.subheader('Browser context')
        start_url=st.text_input('Starting page URL',value='https://arxiv.org')
        mode=st.selectbox('Grounding mode',['hybrid','dom'])
        forced=st.checkbox('Force YOLO (--dom-disabled)',value=False)
        visible=st.checkbox('Show Chromium window',value=False)
        st.write('Approved download folder')
        st.code(str(APPROVED_DOWNLOAD_ROOT))
        st.caption('PDF requests require a separate confirmation button after the exact URL is known.')
    instruction=st.text_area('Instruction',placeholder='Search for graph neural networks on arxiv.org',height=90)
    if st.session_state.get('history_origin')!=start_url:
        st.session_state['history_origin']=start_url
        st.session_state['page_history']=[start_url]
    history=st.session_state.get('page_history',[start_url])
    current_url=history[-1]
    st.caption('Current page: '+current_url)
    if st.button('Preview prediction and plan',type='primary'):
        st.session_state.pop('prepared',None)
        st.session_state.pop('result',None)
        try:
            nlu=get_nlu()
            prediction=nlu.predict(instruction)
            plan=make_plan(instruction,prediction,current_url)
            st.session_state['prepared']={'command':instruction,'prediction':prediction,'plan':plan,
                                         'start_url':start_url,'current_url':current_url,'mode':mode,'forced':forced,'visible':visible}
            st.session_state.pop('result',None)
        except (ClarificationNeeded,UnsupportedInstruction,ValueError) as exc:
            st.error(str(exc))
            if 'nlu' in locals():
                st.json(nlu.predict(instruction))
    prepared=st.session_state.get('prepared')
    if prepared:
        pred=prepared['prediction']
        a,b,c=st.columns(3)
        a.metric('Intent',pred['intent'])
        b.metric('Confidence',f'{pred["confidence"]:.4f}')
        c.metric('Validation threshold',f'{pred["threshold"]:.4f}')
        st.write('Slots')
        st.json(pred['slots'])
        st.write('Validated plan')
        st.json(prepared['plan'])
        cal=get_nlu().calibration
        st.caption(f'Calibration: silver validation; accepted precision {cal["accepted_precision"]:.4f}, coverage {cal["coverage"]:.4f}.')
        changed=(instruction!=prepared['command'] or start_url!=prepared['start_url']
                 or mode!=prepared['mode'] or forced!=prepared['forced'] or visible!=prepared['visible'])
        if st.button('Run plan',disabled=changed):
            log_area=st.empty()
            live=[]
            def update(event):
                live.append(event)
                log_area.code('\n'.join(f'{e["elapsed_seconds"]:.2f}s {e["event"]}: '+str(e.get('result',{}).get('status',e.get('method',''))) for e in live[-30:]))
            back=prepared['plan']['steps'][0]['action']=='back'
            context_urls=history[-2:] if back and len(history)>1 else [prepared['current_url']]
            result=browser_worker({'command':prepared['command'],'start_urls':context_urls,
                                   'mode':prepared['mode'],'dom_disabled':prepared['forced'],
                                   'headless':not prepared['visible']},on_event=update)
            st.session_state['result']=result
            if result.get('final_url') and result['status'] in ['success','confirmation_required']:
                if back and result['status']=='success' and len(history)>1:
                    history=history[:-1]
                elif result['final_url']!=history[-1]:
                    history=history+[result['final_url']]
                st.session_state['page_history']=history
                st.session_state['prepared']['current_url']=history[-1]
    result=st.session_state.get('result')
    if result:
        show_result(result)
        pending=result.get('pending_download')
        if result['status']=='confirmation_required' and pending:
            st.warning('Download requires your explicit confirmation.')
            st.write('PDF URL:',pending['url'])
            st.write('Destination:',pending['folder'])
            if st.button('Confirm this PDF download'):
                try:
                    downloaded=browser_worker({'action':'approve_download','pending':pending,'user_confirmed':True})
                    result['status']='success'
                    result['steps']+=1
                    result['elapsed_seconds']+=downloaded.get('elapsed_seconds',0)
                    result['pending_download']=None
                    result['step_results'].append(downloaded)
                    result['reason']='Confirmed PDF downloaded and validated'
                    st.session_state['result']=result
                    st.success('Valid PDF saved: '+downloaded['file_path'])
                    st.json(downloaded['postcondition'])
                    st.rerun()
                except Exception as exc:
                    st.error(type(exc).__name__+': '+str(exc))
with metrics:
    st.subheader('Real reports from artifacts')
    choices=list((ROOT/'artifacts/agent_benchmarks').glob('*/report.json')) if (ROOT/'artifacts/agent_benchmarks').exists() else []
    choices=sorted(choices,key=lambda p:p.stat().st_mtime,reverse=True)
    if choices:
        selected=st.selectbox('Agent benchmark report',choices,format_func=lambda p:p.parent.name)
        report=json.loads(selected.read_text(encoding='utf-8'))
        st.json(report['summary'])
        st.dataframe(report['tasks'],use_container_width=True)
    else:
        st.info('No agent benchmark has been run yet.')
    for name in ['bilstm_s2','svm_v1']:
        path=ROOT/'artifacts/phase2'/name/'run.json'
        if path.exists():
            with st.expander(name+' actual training metadata'):
                st.json(json.loads(path.read_text(encoding='utf-8')))
    for name in ['yolo_pre_v1','yolo_random_v1']:
        path=ROOT/'artifacts/phase2'/name/'evaluation_val/metrics.json'
        if path.exists():
            with st.expander(name+' actual validation metrics'):
                st.json(json.loads(path.read_text(encoding='utf-8'))['cohorts']['all'])
