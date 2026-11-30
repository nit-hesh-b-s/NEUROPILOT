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
import time
from neuropilot.agent.voice import SpeechRecognizer,SpeechError,audio_digest,submission_key
from neuropilot.agent.trace import Trace
from neuropilot.agent.goal_parser import parse_goal
from neuropilot.agent.research_planner import make_research_plan
from neuropilot.agent.research_ui import render_research,action_text,progress_text
from neuropilot.agent.discovery_parser import parse_discovery
from neuropilot.agent.discovery_runner import make_plan as make_discovery_plan
from neuropilot.agent.discovery_ui import render_discovery
from neuropilot.agent.instruction_guide import render_instruction_guide
from neuropilot.agent.gemini_interpreter import interpret,compile_decision,configured,GeminiError,DEFAULT_MODEL

st.set_page_config(page_title='NeuroPilot agent demo',layout='wide')
st.title('NeuroPilot — minimal browser agent')
st.caption('CPU inference · DOM/accessibility first · provisional-label models · explicit PDF confirmation')


@st.cache_resource
def get_nlu():
    return NLU()


@st.cache_resource
def get_speech():
    return SpeechRecognizer()


def discovery_settings(start_url,mode,forced,visible,channel):
    return {'start_url':start_url,'mode':mode,'forced':forced,'visible':visible,'channel':channel,
        'results':st.session_state.get('search_result_limit',5),'pages':st.session_state.get('search_page_limit',8),
        'max_mib':st.session_state.get('search_file_limit',50),'fallback':st.session_state.get('search_fallback',True)}


def prepare_command(command,source,current_url,start_url,mode,forced,visible,channel):
    if st.session_state.get('instruction_interpreter')=='Gemini API':
        return prepare_gemini(command,source,current_url,start_url,mode,forced,visible,channel)
    st.session_state.pop('gemini_preview',None)
    return prepare_existing(command,source,current_url,start_url,mode,forced,visible,channel)


def prepare_existing(command,source,current_url,start_url,mode,forced,visible,channel):
    started=time.perf_counter()
    prediction=get_nlu().predict(command)
    routing=parse_goal(command,recent_months=st.session_state.get('research_recent_months',12))
    if routing['kind']=='research_collection':
        st.session_state['research_prepared']={'id':uuid.uuid4().hex,'command':command,'prediction':prediction,
            'plan':make_research_plan(command,routing['goal']),'source':st.session_state.get('research_source','arXiv (live)'),
            'recent_months':st.session_state.get('research_recent_months',12),'channel':channel,'visible':visible}
        st.session_state.pop('discovery_prepared',None)
        st.session_state.pop('discovery_result',None)
        st.session_state.pop('prepared',None)
        st.session_state.pop('result',None)
        st.session_state.pop('research_result',None)
        return False
    st.session_state.pop('research_prepared',None)
    try:
        search_goal=parse_discovery(command,start_url,
            default_count=st.session_state.get('search_result_limit',5),
            inspect_pages=st.session_state.get('search_page_limit',8),
            max_mib=st.session_state.get('search_file_limit',50),
            allow_fallback=st.session_state.get('search_fallback',True)) if routing['kind']=='simple' else None
        if search_goal:
            settings=discovery_settings(start_url,mode,forced,visible,channel)
            st.session_state['discovery_prepared']={'id':uuid.uuid4().hex,'goal':search_goal,'plan':make_discovery_plan(search_goal),
                'prediction':prediction,'channel':channel,'visible':visible,'mode':mode,'forced':forced,'settings':settings,'input_source':source}
            for key in ['prepared','result','discovery_result']:st.session_state.pop(key,None)
            return False
        st.session_state.pop('discovery_prepared',None)
        plan=make_plan(command,prediction,current_url)
    except (ClarificationNeeded,UnsupportedInstruction,ValueError) as exc:
        trace=Trace(ROOT/'artifacts/agent_runs')
        trace.emit('prediction',command=command,prediction=prediction,input_source=source)
        result={'status':'rejected' if isinstance(exc,UnsupportedInstruction) else 'clarification_required',
            'reason':str(exc),'prediction':prediction,'plan':None,'steps':0,'retries':0,
            'elapsed_seconds':time.perf_counter()-started,'trace_path':str(trace.path),'screenshots':[],'step_results':[]}
        trace.emit('finished',result=result)
        st.session_state.pop('prepared',None)
        st.session_state['result']=result
        return False
    st.session_state['prepared']={'id':uuid.uuid4().hex,'command':command,'prediction':prediction,
        'plan':plan,'source':source,'start_url':start_url,'current_url':current_url,
        'mode':mode,'forced':forced,'visible':visible,'channel':channel}
    st.session_state.pop('result',None)
    return True


def prepare_gemini(command,source,current_url,start_url,mode,forced,visible,channel):
    # Clear stale executable previews before a failed/new interpretation; raw data stays on disk.
    for key in ['prepared','research_prepared','discovery_prepared','gemini_preview']:
        st.session_state.pop(key,None)
    try:
        with st.spinner('Interpreting with Google Gemini API...'):
            interpretation=interpret(command,result_count=st.session_state.get('search_result_limit',5),
                recent_months=st.session_state.get('research_recent_months',12))
            compiled=compile_decision(interpretation,current_url,
                max_mib=st.session_state.get('search_file_limit',50),
                inspect_pages=st.session_state.get('search_page_limit',8),
                allow_fallback=st.session_state.get('search_fallback',True))
        prediction=get_nlu().predict(command)  # Actual original-input BiLSTM output, never replaced by API output.
        st.session_state['gemini_preview']=compiled
        if compiled['kind']=='existing':
            # Preserve the trained single-command gate and existing browser-sequence parser.
            ready=prepare_existing(command,source,current_url,start_url,mode,forced,visible,channel)
            for key in ['prepared','research_prepared','discovery_prepared']:
                if st.session_state.get(key):
                    st.session_state[key]['interpreter_mode']='Gemini API'
            return ready
        shared={'id':uuid.uuid4().hex,'command':command,'prediction':prediction,'channel':channel,
                'visible':visible,'interpretation':interpretation,'input_source':source,'interpreter_mode':'Gemini API'}
        if compiled['kind']=='research':
            st.session_state['research_prepared']={**shared,'plan':compiled['plan'],
                'source':st.session_state.get('research_source','arXiv (live)'),
                'recent_months':st.session_state.get('research_recent_months',12)}
        else:
            st.session_state['discovery_prepared']={**shared,'goal':compiled['goal'],'plan':compiled['plan'],
                'input_instruction':command,'mode':mode,'forced':forced,
                'settings':discovery_settings(start_url,mode,forced,visible,channel)}
        for key in ['result','research_result','discovery_result']:
            st.session_state.pop(key,None)
    except (GeminiError,ValueError) as exc:
        st.error(str(exc))
        st.caption('No action prepared. Edit the instruction or select Existing interpreter; API failures never execute a fallback silently.')
    return False


def clear_voice():
    generation=st.session_state.get('voice_generation',0)
    st.session_state.pop('voice_recording_'+str(generation),None)
    st.session_state['voice_generation']=generation+1
    for key in ['voice_recognized','voice_transcript','voice_transcribed_sha','voice_metadata']:
        st.session_state.pop(key,None)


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
    technical=st.session_state.get('show_technical_details',False)
    st.subheader('Final status')
    st.write(result['status'])
    if not result.get('plan') and technical:
        st.json(result['prediction'])
    if result.get('status')=='success':
        for step in result.get('step_results',[]):
            if step.get('file_path'):
                st.success('Valid PDF saved: '+step['file_path'])
                if technical:st.json(step['postcondition'])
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
    for index,step in enumerate(result.get('step_results',[]),1):
        st.write(str(index)+'. '+step.get('postcondition',{}).get('name','Browser action')+': '+step.get('status',''))
    if technical:
        st.json(result.get('step_results',[]))
        st.caption('Trace: '+result['trace_path'])
        with st.expander('Execution trace'):
            st.code(Path(result['trace_path']).read_text(encoding='utf-8'),language='json')
    st.download_button('Download run trace',Path(result['trace_path']).read_bytes(),
                       file_name='neuropilot-trace.jsonl',mime='application/jsonl')


demo,metrics=st.tabs(['Agent','Metrics'])
with demo:
    with st.sidebar:
        st.subheader('Browser context')
        st.selectbox('Instruction interpreter',['Existing interpreter','Gemini API'],key='instruction_interpreter')
        if st.session_state['instruction_interpreter']=='Gemini API':
            st.caption('Google Gemini API: '+os.environ.get('NEUROPILOT_GEMINI_MODEL',DEFAULT_MODEL)+'. This is API inference, not NeuroPilot model training.')
            st.caption('Preview sends your typed/edited instruction to Google. Browser pages, audio, files and credentials are not sent. Use a free-tier project; billing/quota are controlled by Google.')
            if not configured():st.info('Set GEMINI_API_KEY in the launching terminal and restart. No API key is stored in the app.')
        start_url=st.text_input('Starting page URL',value='https://arxiv.org')
        mode=st.selectbox('Grounding mode',['hybrid','dom'])
        forced=st.checkbox('Force YOLO (--dom-disabled)',value=False)
        channel=st.selectbox('Automation browser',['chrome','chromium'],help='chrome uses installed Google Chrome in an isolated profile')
        visible=st.checkbox('Show browser window',value=False)
        st.write('Approved download folder')
        st.text(str(APPROVED_DOWNLOAD_ROOT))
        technical=st.checkbox('Show technical details',value=False,key='show_technical_details')
        st.caption('PDF requests require a separate confirmation button after the exact URL is known.')
        st.subheader('Research settings')
        recent_months=st.number_input('Recent window (months)',min_value=1,max_value=60,value=12,step=1,key='research_recent_months')
        research_source=st.selectbox('Research metadata source',['arXiv (live)','Local research fixture (fictional test data)'],key='research_source')
        st.caption('Recent is anchored to today at preview. arXiv dates are initial submissions. Local fixture records are fictional.')
        st.caption('The research source applies to paper collections. Other search requests use the Starting page URL.')
        with st.expander('Search and download settings'):
            st.number_input('Maximum search results',min_value=1,max_value=10,value=5,step=1,key='search_result_limit')
            st.number_input('Maximum pages to inspect',min_value=1,max_value=10,value=8,step=1,key='search_page_limit')
            st.number_input('Maximum file size (MiB)',min_value=1,max_value=1024,value=50,step=1,key='search_file_limit')
            st.checkbox('Allow another source if the starting source is blocked',value=True,key='search_fallback')
            st.caption('Fallback sources are disclosed. Account restrictions and human-verification checks are never bypassed.')


    render_instruction_guide()
    instruction=st.text_area('Instruction',placeholder='Search for graph neural networks on arxiv.org',height=90,key='typed_instruction')
    if st.session_state.get('history_origin')!=start_url:
        st.session_state['history_origin']=start_url
        st.session_state['page_history']=[start_url]
        st.session_state.pop('viewport_state',None)
    history=st.session_state.get('page_history',[start_url])
    current_url=history[-1]
    st.caption('Current page: '+current_url)
    pending_now=bool(st.session_state.get('result',{}).get('pending_download')) or st.session_state.get('research_result',{}).get('status')=='AWAITING_APPROVAL'
    execute_voice=False
    if st.button('Preview prediction and plan',type='primary',disabled=pending_now):
        prepare_command(instruction,'typed',current_url,start_url,mode,forced,visible,channel)
    with st.expander('Voice Commands',expanded=False):
        st.caption('Record → transcribe locally → edit → explicitly execute. English, CPU INT8; audio is not saved to disk.')
        st.caption('If Chrome denies access or no microphone is found, allow Microphone in site settings, reconnect it, or keep using typed input.')
        generation=st.session_state.get('voice_generation',0)
        recording=st.audio_input('Record a voice instruction',key='voice_recording_'+str(generation))
        data=recording.getvalue() if recording else b''
        digest=audio_digest(data) if data else None
        if data:
            st.audio(data,format='audio/wav')
        if st.button('Transcribe recording',disabled=not data or digest==st.session_state.get('voice_transcribed_sha')):
            try:
                with st.spinner('Transcribing on CPU…'):
                    recognized=get_speech().transcribe(data)
                st.session_state['voice_recognized']=recognized['text']
                st.session_state['voice_transcript']=recognized['text']
                st.session_state['voice_transcribed_sha']=digest
                st.session_state['voice_metadata']={k:v for k,v in recognized.items() if k!='text'}
            except Exception as exc:
                st.error(str(exc) if isinstance(exc,SpeechError) else 'Speech recognition unavailable. Typed commands still work. '+type(exc).__name__)
        if st.session_state.get('voice_recognized'):
            st.write('Recognized text:',st.session_state['voice_recognized'])
        transcript=st.text_area('Editable voice transcript',key='voice_transcript',
                               placeholder='Recognized words appear here; correct them before executing.')
        fresh=bool(digest and digest==st.session_state.get('voice_transcribed_sha'))
        context={'url':start_url,'mode':mode,'forced':forced,'channel':channel}
        voice_key=submission_key(digest,transcript,context)
        consumed=voice_key in st.session_state.get('voice_submitted',[])
        if st.button('Execute Voice Command',disabled=not fresh or not transcript.strip() or consumed or pending_now):
            st.session_state.setdefault('voice_submitted',[]).append(voice_key)
            execute_voice=prepare_command(transcript.strip(),'voice',current_url,start_url,mode,forced,visible,channel)
        st.button('Clear voice recording and transcript',on_click=clear_voice)
        if consumed:
            st.caption('This voice submission was already handled. Edit the transcript or clear and record again.')
    gemini_preview=st.session_state.get('gemini_preview')
    if gemini_preview:
        info=gemini_preview['interpretation']
        st.caption('Interpreter: '+info['provider']+' / '+info['model_version']+' | '+f"{info['elapsed_seconds']:.2f}s"+' | separate from raw BiLSTM predictions')
        if gemini_preview.get('source_url'):st.write('Selected starting source:',gemini_preview['source_url'])
        if gemini_preview.get('canonical_instruction'):
            st.write('Compiled instruction for the restricted executor:',gemini_preview['canonical_instruction'])
        st.caption('Review the interpretation before running. Exact file approval is still required.')
        if technical:
            with st.expander('Gemini interpretation details'):st.json(info)
    if pending_now:
        st.info('Confirm or cancel the pending PDF before submitting another instruction.')
    prepared=st.session_state.get('prepared')
    if prepared:
        pred=prepared['prediction']
        st.caption('Input source: '+prepared['source'])
        a,b,c=st.columns(3)
        if prepared['plan'].get('routing')=='deterministic_browser_sequence':
            a.metric('Workflow','Browser sequence')
            b.metric('Actions',len(prepared['plan']['steps']))
            c.metric('Routing','Deterministic')
        else:
            a.metric('Intent',pred['intent'])
            b.metric('Confidence',f'{pred["confidence"]:.4f}')
            c.metric('Validation threshold',f'{pred["threshold"]:.4f}')
        st.write('Slots')
        for slot in pred['slots']:
            st.write(slot['type'].replace('_',' ').title()+': '+slot['text'])
        st.write('Validated plan — deterministic planner output')
        for index,step in enumerate(prepared['plan']['steps'],1):
            st.write(str(index)+'. '+action_text(step))
        if technical:
            with st.expander('Raw BiLSTM prediction'):
                st.json(pred)
                st.json(prepared['plan'])
        cal=get_nlu().calibration
        st.caption(f'Calibration: silver validation; accepted precision {cal["accepted_precision"]:.4f}, coverage {cal["coverage"]:.4f}.')
        changed=((prepared['source']=='typed' and instruction!=prepared['command']) or start_url!=prepared['start_url']
                 or mode!=prepared['mode'] or forced!=prepared['forced'] or visible!=prepared['visible']
                 or channel!=prepared['channel']) if prepared['source']=='typed' else (
                 transcript.strip()!=prepared['command'] or start_url!=prepared['start_url']
                 or mode!=prepared['mode'] or forced!=prepared['forced'] or channel!=prepared['channel'])
        changed=changed or prepared.get('interpreter_mode','Existing interpreter')!=st.session_state.get('instruction_interpreter','Existing interpreter')
        if changed:st.caption('Inputs changed. Click Preview prediction and plan again before running.')
        consumed=prepared['id'] in st.session_state.get('executed_requests',[])
        run_clicked=st.button('Run plan',disabled=changed or consumed or pending_now)
        if (run_clicked or execute_voice) and not consumed:
            st.session_state.setdefault('executed_requests',[]).append(prepared['id'])
            log_area=st.empty()
            live=[]
            def update(event):
                live.append(event)
                if technical:
                    log_area.code('\n'.join(f'{e["elapsed_seconds"]:.2f}s {e["event"]}: '+str(e.get('result',{}).get('status',e.get('method',''))) for e in live[-30:]))
                else:
                    log_area.info(progress_text(event))
            back=prepared['plan']['steps'][0]['action']=='back'
            context_urls=history[-2:] if back and len(history)>1 else [prepared['current_url']]
            result=browser_worker({'command':prepared['command'],'start_urls':context_urls,
                                   'mode':prepared['mode'],'dom_disabled':prepared['forced'],
                                   'headless':not prepared['visible'],'browser_channel':prepared['channel'],'input_source':prepared['source'],'viewport_state':st.session_state.get('viewport_state')},on_event=update)
            result['input_source']=prepared['source']
            if result.get('viewport_state'):st.session_state['viewport_state']=result['viewport_state']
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
            if st.button('Cancel this PDF download'):
                trace_path=Path(result['trace_path'])
                with trace_path.open('a',encoding='utf-8') as stream:
                    stream.write(json.dumps({'event':'download_cancelled','url':pending['url'],
                        'confirmation':'explicit UI cancellation'})+'\n')
                result['pending_download']=None
                result['status']='cancelled'
                result['reason']='PDF download cancelled; no request sent'
                st.rerun()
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
                    if technical:st.json(downloaded['postcondition'])
                    st.rerun()
                except Exception as exc:
                    st.error(type(exc).__name__+': '+str(exc))
    render_research(browser_worker,channel,visible,research_source,recent_months)
    render_discovery(browser_worker,discovery_settings(start_url,mode,forced,visible,channel),instruction,transcript)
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
