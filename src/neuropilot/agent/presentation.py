"""Readable views of recorded outcomes; no generated results or invented progress."""
from pathlib import Path
from urllib.parse import urlparse

def clean(value):
    return str(value or '').replace('<','&lt;').replace('>','&gt;')

def records(state):return state.get('results',state.get('papers',[]))

def summary(state,prepared=None):
    status=state.get('status','READY').upper()
    s=state.get('summary',{})
    goals=[];sites=[]
    if prepared or state.get('task_summaries'):
        tasks=prepared.get('children',[prepared]) if prepared else state['task_summaries']
        for t in tasks:
            g=t.get('goal',t.get('plan',{}).get('goal',{}))
            goal=g.get('topic',g.get('query',t.get('kind','Browser task')))
            selected=g.get('requested_count',g.get('result_limit'))
            if selected:goal+=f" (inspect up to {t.get('candidate_count') or selected}; select {selected})"
            window=g.get('date_range',{})
            if window.get('start'):goal+='; initial submissions '+window['start']+' to '+window['end']
            goals.append(goal)
            navigation=[step['url'] for step in t.get('plan',{}).get('steps',[]) if isinstance(step,dict) and step.get('action')=='navigate']
            for url in navigation or ([t['source_url']] if t.get('source_url') else []):sites.append(urlparse(url).hostname or url)
    if not sites:sites=list(dict.fromkeys(r.get('source','') for r in records(state) if r.get('source')))
    instruction=state.get('original_instruction',(prepared or {}).get('original_instruction',''))
    return f"### Task summary\n{clean(instruction) or 'Enter or speak an instruction to start.'}\n\n**Goal:** {clean('; '.join(goals)) or '—'}  \n**Selected sources:** {clean(', '.join(dict.fromkeys(sites))) or 'Automatic'}  \n**Status:** {status}  \n**Requested:** {s.get('requested','—')} · **Results:** {s.get('selected',len(records(state)))} · **Verified pages:** {s.get('verified_results',s.get('abstracts_verified',0))} · **Verified downloads:** {s.get('downloaded_verified',s.get('verified_downloads',0))}"

def result_rows(state):
    rows=[]
    for i,r in enumerate(records(state),1):
        metadata=r.get('published_date') or '; '.join(x for x in [
            str(r['stars'])+' GitHub stars' if r.get('stars') is not None else '',
            ', '.join(r.get('file_formats',[])),
            str(r['source_reported_bytes'])+' bytes' if r.get('source_reported_bytes') is not None else ''] if x)
        description=r.get('abstract',r.get('snippet',''))[:700]
        if r.get('authors'):metadata+='; Authors: '+'; '.join(r['authors'])
        if r.get('pdf_url'):description='PDF: '+r['pdf_url']+'\n'+description
        rows.append([i,r.get('title',''),r.get('source',''),metadata,r.get('relevance_score',''),
                     r.get('abstract_url',r.get('url','')),r.get('readme_url',''),description])
    return rows

def file_rows(state):
    return [[f.get('result_index',''),f.get('result_title',f.get('title','')),Path(f.get('destination') or f.get('file_path') or f.get('title','')).name,
        f.get('extension',''),f.get('url',''),f.get('destination',f.get('file_path','')),
        f.get('approval_status',''),f.get('download_status',''),f.get('binding_error') or f.get('error') or f.get('scope_note','')] for f in state.get('files',[])]


def source_downloads(state):
    """Offer approved source bytes, separately from CSV/JSON reports."""
    if state.get('status')=='RUNNING':return []
    from .executor import APPROVED_DOWNLOAD_ROOT
    import hashlib
    root=APPROVED_DOWNLOAD_ROOT.resolve();paths=[]
    selected={(r.get('abstract_url') or r.get('url','')).split('#',1)[0].rstrip('/') for r in records(state)}
    for f in state.get('files',[]):
        if f.get('approval_status')!='approved' or f.get('download_status')!='verified' or not f.get('file_path'):continue
        source=(f.get('result_url') or f.get('source_page') or '').split('#',1)[0].rstrip('/')
        if selected and source not in selected:continue
        path=Path(f['file_path']).resolve()
        if root not in path.parents or not path.is_file() or path.stat().st_size==0:continue
        expected=f.get('verification',{}).get('sha256')
        if expected and hashlib.sha256(path.read_bytes()).hexdigest()!=expected:continue
        paths.append(str(path))
    return list(dict.fromkeys(paths))

def final_text(state):
    status=state.get('status','READY').upper()
    if status in ['READY','RUNNING']:return 'Results appear automatically as the workflow completes.'
    lines=[f"### Final results — {status}"]
    if status=='AWAITING_APPROVAL':lines.append('Review the available exact targets below, then approve the batch once. Check verified page counts and warnings for any incomplete browsing. No files have been approved by the model.')
    elif status=='SUCCESS':lines.append('The recorded requested operations completed successfully.')
    else:lines.append('Some requested operations remain incomplete; see the recorded issues below.')
    if state.get('final_url'):lines.append('Last recorded browser page: '+clean(state['final_url']))
    if state.get('steps') is not None:lines.append(f"Completed browser actions: {state['steps']}; retries: {state.get('retries',0)}.")
    for f in state.get('files',[]):
        if f.get('download_status')=='verified':lines.append('- Saved and verified: '+clean(f.get('file_path',f.get('destination'))))
        elif f.get('error'):lines.append('- File issue: '+clean(f['error']))
    issues=list(state.get('warnings',[]))
    if state.get('reason'):issues.append(state['reason'])
    if state.get('error'):issues.append(state['error'])
    lines.extend('- '+clean(v) for v in dict.fromkeys(issues))
    return '\n\n'.join(lines)

def exports(state):
    if state.get('status')=='RUNNING':return []
    paths=list(state.get('reports',{}).values())
    if state.get('trace_path'):paths.append(state['trace_path'])
    return list(dict.fromkeys(p for p in paths if isinstance(p,str) and Path(p).is_file() and Path(p).suffix in ['.csv','.json','.jsonl']))

def screenshot(state):
    shots=list(state.get('screenshots',[]))
    for r in records(state):
        check=r.get('inspection',r.get('abstract_verification',{}))
        if check.get('screenshot_path'):shots.append(check['screenshot_path'])
    return next((p for p in reversed(shots) if Path(p).is_file()),None)

def progress_text(events):
    if not events:return 'Ready. No browser operation has started.'
    last=events[-1]
    name=last.get('event','').replace('_',' ')
    complete=sum(any(x in e.get('event','') for x in ['finished','verified','checked','completed']) for e in events)
    failed=sum(any(x in e.get('event','') for x in ['failed','error']) for e in events)
    return f"**Current activity:** {clean(name)}  \n**Recorded completed events:** {complete} · **Recorded failure events:** {failed}  \nProgress reflects actual worker events; no estimated percentage."
