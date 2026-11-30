"""Readable search results and explicit per-file confirmation; diagnostics remain optional."""
import json,uuid
from pathlib import Path
import streamlit as st
from .discovery_runner import load,RUNS,make_plan

MESSAGES={'discovery_started':'Preparing your search...','discovery_search':'Searching the selected source...',
 'discovery_source_failed':'This source could not return results. Checking permitted alternatives...',
 'discovery_ranked':'Matching results ranked. Inspecting their pages...',
 'discovery_inspecting':'Checking a candidate page for relevant content and files...',
 'discovery_result':'Search completed. Review the results below.',
 'discovery_error':'Search could not complete. See the source details below.'}


def render_discovery(worker,settings,instruction,transcript):
    preview=st.session_state.get('discovery_prepared')
    state=st.session_state.get('discovery_result')
    saved=st.query_params.get('search')
    if saved and not state and not preview:
        try:
            state=load(RUNS/saved/'state.json');st.session_state['discovery_result']=state
        except (OSError,ValueError) as exc:st.error('Saved search could not be opened: '+str(exc))
    if not preview and not state:return
    technical=st.session_state.get('show_technical_details',False)
    st.subheader('Search and collect')
    if preview:
        goal=preview['goal']
        st.write('Search topic:',goal['query'])
        st.write('Starting source:',goal['starting_url'])
        st.caption(f"Up to {goal['result_limit']} results, {goal['inspect_pages']} inspected pages, {goal['max_mib']} MiB per approved file. Relevance uses matching words/descriptions, not a neural semantic score.")
        for i,step in enumerate(preview['plan']['steps'],1):st.write(str(i)+'. '+step)
        if technical:
            with st.expander('Search technical details'):
                st.json(goal);st.json(preview['prediction'])
        consumed=preview['id'] in st.session_state.get('discovery_executed',[])
        current=transcript if preview.get('input_source')=='voice' else instruction
        changed=preview['settings']!=settings or current.strip()!=preview.get('input_instruction',goal['original_instruction'])
        changed=changed or preview.get('interpreter_mode','Existing interpreter')!=st.session_state.get('instruction_interpreter','Existing interpreter')
        if changed:st.warning('Search settings changed. Preview your instruction again.')
        if st.button('Run search and collect',disabled=consumed or changed,key='run_discovery'):
            st.session_state.setdefault('discovery_executed',[]).append(preview['id'])
            progress=st.empty()
            def update(event):
                text=MESSAGES.get(event['event'],'Processing your search...')
                if event.get('provider'):text+=' Source: '+event['provider']
                progress.info(text)
            try:
                st.session_state['discovery_result']=worker({'action':'discovery_start','goal':goal,'browser_channel':preview['channel'],
                    'headless':not preview['visible'],'mode':preview['mode'],'dom_disabled':preview['forced'],
                    'interpretation':preview.get('interpretation'),'raw_bilstm_original':preview['prediction']},on_event=update)
                st.rerun()
            except Exception as exc:st.error('Search worker failed: '+str(exc))
    state=st.session_state.get('discovery_result')
    if not state:return
    if not preview:st.write('Search topic:',state['goal']['query'])
    st.write('Search status:',state['status'])
    st.write('Source used:',state.get('actual_provider',state['goal']['provider']))
    for warning in state.get('warnings',[]):st.warning(warning)
    if state.get('error'):st.error(state['error'])
    summary=state.get('summary',{})
    for col,(k,label) in zip(st.columns(4),[('results','Results'),('pages_inspected','Pages inspected'),('file_options','File options'),('verified_downloads','Files saved')]):
        col.metric(label,summary.get(k,0))
    st.caption('Only the inspected candidate pool is covered; this is not an exhaustive search of the Internet.')
    for i,row in enumerate(state['results'],1):
        with st.expander(str(i)+'. '+row['title'],expanded=True):
            st.write(row['url']);st.write(row.get('snippet','')[:1500])
            st.caption('Source: '+row['source']+' | Resource: '+row.get('resource_type','web result'))
            if row.get('license'):st.write('Reported license:',row['license'])
            if row.get('readme_url'):st.write('README:',row['readme_url'])
            if row.get('readme_error'):st.warning('README unavailable: '+row['readme_error'])
            if row.get('documentation_scan_status')=='completed':
                pdfs=[f for f in row.get('documentation_files',[]) if f['extension']=='.pdf']
                if pdfs:
                    st.write('PDF documentation:')
                    for document in pdfs:st.write(document['title']+': '+document['url'])
                else:st.caption('No PDF documentation found in '+('the inspected part of the repository tree.' if row.get('tree_truncated') else 'the complete returned repository tree.'))
            if row.get('file_formats'):st.write('File formats:',', '.join(row['file_formats']))
            if row.get('source_reported_bytes') is not None:st.write('Source-reported dataset size:',str(row['source_reported_bytes'])+' bytes')
            if row.get('dataset_file_inventory'):
                with st.container():
                    st.dataframe(row['dataset_file_inventory'][:20],use_container_width=True)

            inspection=row.get('inspection',{})
            if inspection.get('status')=='failed':st.caption('Page inspection unavailable: '+inspection['error'])
            elif inspection:st.caption('Page inspection: '+inspection['status'])
    if state.get('comparison'):
        st.write('Dataset comparison')
        st.dataframe(state['comparison'],use_container_width=True)
        st.caption('Source-reported dataset size and summed listed-file sizes can differ. The actual transfer limit is checked before and during download.')
    if state['files']:
        st.write('Downloadable files')
        st.caption('No file is saved until you confirm its exact URL and destination. Downloaded content is never executed or extracted.')
    for i,f in enumerate(state['files'],1):
        with st.expander('File '+str(i)+': '+f['title'],expanded=f['approval_status']=='available'):
            st.write('Source page:',f['source_page']);st.write('Download URL:',f['url'])
            st.text('Destination: '+f['destination'])
            st.write('Type:',f['extension'],'Maximum:',str(f['max_bytes']//1024**2)+' MiB')
            if f.get('size_bytes') is not None:st.write('Source-reported file size:',str(f['size_bytes'])+' bytes')
            st.write('Approval:',f['approval_status'],'Download:',f['download_status'])
            if f.get('error'):st.error(f['error'])
            if f.get('file_path'):st.success('Verified file saved: '+f['file_path'])
            if f.get('verification'):
                st.caption('Validation: '+f['verification'].get('validation','format validation'))
                if technical:st.json(f['verification'])
            if f['approval_status']=='available':
                too_large=isinstance(f.get('size_bytes'),int) and f['size_bytes']>f['max_bytes']
                if too_large:st.warning('The source-reported size exceeds this runâ€™s limit. Increase the file-size setting and preview a new run before approving.')
                yes=st.button('Confirm file '+str(i),disabled=too_large,key=state['id']+f['id']+'_yes')
                no=st.button('Skip file '+str(i),key=state['id']+f['id']+'_no')
                if yes or no:
                    try:
                        st.session_state['discovery_result']=worker({'action':'discovery_decide','state_path':state['state_path'],'file_id':f['id'],
                            'url':f['url'],'destination':f['destination'],'approved':yes,'user_confirmed':yes})
                        st.rerun()
                    except Exception as exc:st.error('File decision failed: '+str(exc))
    if state['files'] and any(f['approval_status']=='available' for f in state['files']):
        if st.button('Finish without more downloads'):
            st.session_state['discovery_result']=worker({'action':'discovery_finish','state_path':state['state_path']})
            st.rerun()
    for key,label in [('results_csv','Download search results CSV'),('files_csv','Download file outcomes CSV'),('json','Download search report JSON')]:
        if state.get('reports',{}).get(key):st.download_button(label,Path(state['reports'][key]).read_bytes(),file_name='search-'+Path(state['reports'][key]).name)
    st.caption('Saved search: http://127.0.0.1:8502/?search='+state['id'])
    if technical:
        with st.expander('Search execution trace'):
            st.code(Path(state['trace_path']).read_text(encoding='utf-8'),language='json')
    st.download_button('Download search trace',Path(state['trace_path']).read_bytes(),file_name='search-trace.jsonl')
