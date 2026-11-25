"""Small results section; existing typed/voice controls route here without replacement."""
import json
from pathlib import Path
import streamlit as st
from .research_report import report_rows
from .research_runner import load_state,RUNS


def render_research(browser_worker,channel,visible,source,recent_months):
    prepared=st.session_state.get('research_prepared')
    result=st.session_state.get('research_result')
    saved=st.query_params.get('collection')
    if saved and not prepared and not result:
        try:
            # load_state restricts this to a UUID state.json inside research artifacts.
            result=load_state(RUNS/saved/'state.json')
            st.session_state['research_result']=result
        except (OSError,ValueError) as exc:
            st.error('Saved research collection could not be opened: '+str(exc))
    if not prepared and not result:return
    st.subheader('Research Collection')
    st.caption('Deterministic goal parsing; raw BiLSTM classification is shown separately. No download before per-paper confirmation.')
    if prepared:
        st.write('Original research instruction:',prepared['command'])
        st.write('Parsed research goal')
        st.json(prepared['plan']['goal'])
        st.info('Date window: '+str(prepared['plan']['goal']['date_range']['start'] or 'no lower bound')+' through '+prepared['plan']['goal']['date_range']['end']+
                '. Dates mean initial arXiv submission, not journal publication.')
        st.write('Research execution plan')
        st.json(prepared['plan'])
        with st.expander('Research instruction — raw BiLSTM output (not workflow classification)'):
            st.json(prepared['prediction'])
        changed=(source!=prepared['source'] or recent_months!=prepared['recent_months'] or channel!=prepared['channel'] or visible!=prepared['visible'])
        consumed=prepared['id'] in st.session_state.get('research_executed',[])
        if changed:st.warning('Research settings changed. Preview the instruction again.')
        if st.button('Run research collection',disabled=changed or consumed,key='research_run'):
            st.session_state.setdefault('research_executed',[]).append(prepared['id'])
            log=st.empty();events=[]
            def update(event):
                events.append(event)
                log.code('\n'.join(e['event']+': '+str(e.get('paper_id',e.get('status',e.get('error','')))) for e in events[-20:]))
            try:
                st.session_state['research_result']=browser_worker({'action':'research_start','plan':prepared['plan'],
                    'fixture':prepared['source']=='Local research fixture (fictional test data)',
                    'browser_channel':channel,'headless':not visible},on_event=update)
                st.rerun()
            except Exception as exc:st.error('Research worker failed: '+str(exc))
    result=st.session_state.get('research_result')
    if not result:return
    if not prepared:
        st.write('Original research instruction:',result.get('original_instruction',''))
        st.write('Parsed research goal')
        st.json(result.get('goal',{}))
    st.write('Research source:',result['source'])
    if result['source']!='arxiv':st.warning('FICTIONAL LOCAL TEST DATA ONLY. These records are not actual arXiv papers.')
    st.write('Collection status:',result['status'])
    st.json(result.get('summary',{}))
    if result.get('error'):st.error(result['error'])
    if result.get('shortfall'):st.warning(result['shortfall'])
    metadata=result.get('source_result',{})
    if metadata:
        st.caption(metadata['ranking'])
        st.caption(metadata['date_semantics'])
        st.write('Actual metadata request:',metadata['query_url'])
        with st.expander('Ranked qualifying metadata candidates'):
            st.dataframe([{k:p.get(k) for k in ['arxiv_id','title','published_date','relevance_score','pdf_url']} for p in metadata.get('candidates',[])],use_container_width=True)
    for i,paper in enumerate(result.get('papers',[]),1):
        with st.expander(str(i)+'. '+paper['title'],expanded=True):
            st.write('Authors:',', '.join(paper['authors']))
            st.write('Initial submission date:',paper['published_date'])
            st.write('Abstract:',paper['abstract'])
            st.write('Abstract URL:',paper['abstract_url'])
            st.write('PDF URL:',paper.get('pdf_url') or 'Unavailable in source metadata')
            verification=paper.get('abstract_verification',{})
            st.write('Abstract verification:',verification.get('status'))
            if verification.get('visited_url'):st.write('Actual visited URL:',verification['visited_url'])
            if verification.get('screenshot_path'):st.image(verification['screenshot_path'],caption='Actual browser abstract verification',use_container_width=True)
            if verification.get('error'):st.error(verification['error'])
            st.caption('Generated browser command: raw BiLSTM and validated action')
            st.json(verification)
            st.write('Approval:',paper['approval_status'],'Download:',paper['download_status'])
            if paper.get('file_path'):st.success('Verified PDF saved: '+paper['file_path'])
            if paper.get('error'):st.error(paper['error'])
            pending=paper.get('pending')
            if pending and paper['approval_status']=='pending':
                st.warning('Approve this exact PDF URL and destination folder to download this paper.')
                st.code(pending['url']);st.code(pending['folder'])
                st.caption('A unique filename is allocated by the existing download manager only after approval.')
                approve=st.button('Confirm PDF '+str(i),key=result['id']+paper['arxiv_id']+'_approve')
                cancel=st.button('Cancel PDF '+str(i),key=result['id']+paper['arxiv_id']+'_cancel')
                if approve or cancel:
                    try:
                        st.session_state['research_result']=browser_worker({'action':'research_decide','state_path':result['state_path'],
                            'paper_id':paper['arxiv_id'],'url':pending['url'],'folder':pending['folder'],
                            'approved':approve,'user_confirmed':approve})
                        st.rerun()
                    except Exception as exc:
                        st.session_state['research_result']=load_state(result['state_path'])
                        st.error('PDF decision failed: '+str(exc))
    st.write('Final collection table')
    rows=report_rows(result)
    if rows:st.dataframe(rows,use_container_width=True)
    reports=result.get('reports',{})
    if reports:
        st.download_button('Download collection CSV',Path(reports['csv']).read_bytes(),file_name='research-collection.csv',mime='text/csv')
        st.download_button('Download collection JSON',Path(reports['json']).read_bytes(),file_name='research-collection.json',mime='application/json')
    st.write('Research execution progress')
    st.json(result['plan']['stages'])
    with st.expander('Research execution trace'):
        st.code(Path(result['trace_path']).read_text(encoding='utf-8'),language='json')
    st.download_button('Download research trace',Path(result['trace_path']).read_bytes(),file_name='research-trace.jsonl',mime='application/jsonl')
