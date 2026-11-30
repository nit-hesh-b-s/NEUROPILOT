"""Small results section; existing typed/voice controls route here without replacement."""
import json
from pathlib import Path
import streamlit as st
from .research_report import report_rows
from .research_runner import load_state,RUNS


STAGE_LABELS={
    'search_metadata':'Search for papers',
    'filter_rank_select':'Check relevance and dates, then select papers',
    'open_verify_abstracts':'Open and verify abstract pages',
    'show_exact_pdf_targets':'Review the selected PDF links',
    'await_per_paper_approval':'Wait for your PDF approval',
    'download_verify_approved':'Download and validate approved PDFs',
    'export_collection_report':'Prepare the collection report',
}
STATE_LABELS={'pending':'Not started','running':'In progress','waiting':'Waiting for your approval',
              'completed':'Complete','partial':'Partially complete','not_completed':'Not completed','skipped':'Not requested'}


def action_text(step):
    action=step.get('action')
    if action=='navigate':return 'Open '+step['url']
    if action=='search':return 'Search for '+step['query']
    if action=='open_result':return 'Open the first relevant search result'
    if action=='download':return 'Request your approval, then download the PDF'
    if action=='back':return 'Go back to the previous page'
    if action=='scroll':return 'Scroll '+step['direction']+' ('+str(step['amount'])+' pixels)'
    return 'Perform the planned browser action'


def progress_text(event):
    name=event.get('event','')
    if name=='step_started':return action_text(event.get('action',{}))+'...'
    if name in ['step_finished','finished'] and event.get('result',{}).get('status')=='confirmation_required':
        return 'Waiting for your PDF approval.'
    messages={
        'prediction':'Understanding your instruction...',
        'plan':'Preparing the browser actions...',
        'browser_ready':'Browser ready.',
        'grounding':'Locating the page control...',
        'step_finished':'Browser action completed.',
        'finished':'Browser action finished.',
        'step_error':'The action encountered a problem. Checking the result...',
        'research_started':'Preparing your research collection...',
        'search_metadata':'Searching for matching papers...',
        'metadata_selected':'Selected '+str(event.get('selected','the matching'))+' papers.',
        'opening_abstract':'Opening an abstract page...',
        'abstract_checked':'Abstract page checked.',
        'research_result':'Research collection updated.',
        'research_error':'The research workflow encountered a problem. See the result below.',
    }
    return messages.get(name,'Working on your request...')


def show_goal(goal,technical=False):
    if technical:
        st.json(goal)
        return
    st.write('Topic:',goal.get('topic',''))
    st.write('Papers requested:',goal.get('requested_count',''))
    actions=[]
    if goal.get('open_abstracts'):actions.append('open abstracts')
    if goal.get('download_pdfs'):actions.append('request approval for PDFs')
    if goal.get('generate_report'):actions.append('prepare a report')
    if actions:st.write('Requested actions:',', '.join(actions))

def render_research(browser_worker,channel,visible,source,recent_months):
    technical=st.session_state.get('show_technical_details',False)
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
    st.caption('Review the plan and selected papers. Each PDF requires your confirmation.')
    if prepared:
        st.write('Original research instruction:',prepared['command'])
        st.write('Parsed research goal')
        show_goal(prepared['plan']['goal'],technical)
        st.info('Date window: '+str(prepared['plan']['goal']['date_range']['start'] or 'no lower bound')+' through '+prepared['plan']['goal']['date_range']['end']+
                '. Dates mean initial arXiv submission, not journal publication.')
        st.write('Research execution plan')
        for index,stage in enumerate(prepared['plan']['stages'],1):
            st.write(str(index)+'. '+STAGE_LABELS.get(stage['name'],stage['name']))
        if technical:
            with st.expander('Research technical details'):
                st.json(prepared['plan'])
                st.json(prepared['prediction'])
        changed=(source!=prepared['source'] or recent_months!=prepared['recent_months'] or channel!=prepared['channel'] or visible!=prepared['visible'])
        changed=changed or prepared.get('interpreter_mode','Existing interpreter')!=st.session_state.get('instruction_interpreter','Existing interpreter')
        if prepared.get('interpretation'):
            current=st.session_state.get('voice_transcript','').strip() if prepared.get('input_source')=='voice' else st.session_state.get('typed_instruction','')
            changed=changed or current!=prepared['command']
        consumed=prepared['id'] in st.session_state.get('research_executed',[])
        if changed:st.warning('Research settings changed. Preview the instruction again.')
        if st.button('Run research collection',disabled=changed or consumed,key='research_run'):
            st.session_state.setdefault('research_executed',[]).append(prepared['id'])
            log=st.empty();events=[]
            def update(event):
                events.append(event)
                if technical:
                    log.code('\n'.join(e['event']+': '+str(e.get('paper_id',e.get('status',e.get('error','')))) for e in events[-20:]))
                else:
                    log.info(progress_text(event))
            try:
                st.session_state['research_result']=browser_worker({'action':'research_start','plan':prepared['plan'],
                    'fixture':prepared['source']=='Local research fixture (fictional test data)',
                    'browser_channel':channel,'headless':not visible,'interpretation':prepared.get('interpretation'),
                    'raw_bilstm_original':prepared['prediction']},on_event=update)
                st.rerun()
            except Exception as exc:st.error('Research worker failed: '+str(exc))
    result=st.session_state.get('research_result')
    if not result:return
    if not prepared:
        st.write('Original research instruction:',result.get('original_instruction',''))
        st.write('Parsed research goal')
        show_goal(result.get('goal',{}),technical)
    st.write('Research source:',result['source'])
    if result['source']!='arxiv':st.warning('FICTIONAL LOCAL TEST DATA ONLY. These records are not actual arXiv papers.')
    st.write('Collection status:',result['status'])
    summary=result.get('summary',{})
    labels={'selected':'Papers selected','abstracts_verified':'Abstracts verified','downloaded_verified':'PDFs saved','pending':'Awaiting approval'}
    values=[(k,label) for k,label in labels.items() if k in summary]
    if values:
        for column,(key,label) in zip(st.columns(len(values)),values):
            column.metric(label,summary[key])
    if technical:st.json(summary)
    if result.get('error'):st.error(result['error'])
    if result.get('shortfall'):st.warning(result['shortfall'])
    metadata=result.get('source_result',{})
    if metadata:
        st.caption(metadata['ranking'])
        st.caption(metadata['date_semantics'])
        if technical:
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
            if technical:
                st.caption('Generated browser command: raw BiLSTM and validated action')
                st.json(verification)
            st.write('Approval:',paper['approval_status'],'Download:',paper['download_status'])
            if paper.get('file_path'):st.success('Verified PDF saved: '+paper['file_path'])
            if paper.get('error'):st.error(paper['error'])
            pending=paper.get('pending')
            if pending and paper['approval_status']=='pending':
                st.warning('Approve this exact PDF URL and destination folder to download this paper.')
                st.write('PDF URL:',pending['url'])
                st.text('Destination folder: '+pending['folder'])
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
    for stage in result['plan']['stages']:
        st.write(STAGE_LABELS.get(stage['name'],stage['name'])+': '+STATE_LABELS.get(stage['state'],stage['state']))
    if technical:
        st.json(result['plan']['stages'])
        with st.expander('Research execution trace'):
            st.code(Path(result['trace_path']).read_text(encoding='utf-8'),language='json')
    st.download_button('Download research trace',Path(result['trace_path']).read_bytes(),file_name='research-trace.jsonl',mime='application/jsonl')
