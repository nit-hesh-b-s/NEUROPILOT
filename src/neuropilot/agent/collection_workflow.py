"""Compose existing bounded workers and bind one approval to exact selected targets."""
import csv
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import uuid
from .nlu import ROOT
from . import research_runner as research,discovery_runner as discovery
from .state_io import write_json

RUNS=ROOT/'artifacts/collections'

def load(path):
    path=Path(path).resolve()
    if path.name!='state.json' or path.parent.parent!=RUNS.resolve() or not re.fullmatch('[a-f0-9]{32}',path.parent.name):
        raise ValueError('Invalid collection path')
    state=json.loads(path.read_text(encoding='utf-8'))
    if Path(state['state_path']).resolve()!=path:raise ValueError('Collection path changed')
    return state

def event(state,name,callback=None,**fields):
    row={'event':name,'timestamp':datetime.now(timezone.utc).isoformat(),'collection_state_path':state['state_path'],**fields}
    with Path(state['trace_path']).open('a',encoding='utf-8') as f:f.write(json.dumps(row,default=str)+'\n')
    if callback:callback(row)

def child_state(child):
    if not child.get('state_path'):return child
    return research.load_state(child['state_path']) if child['kind']=='research' else discovery.load(child['state_path'])

def refresh(state):
    results=[];files=[];comparisons=[];warnings=list(state.get('normalization_notes',[]));shots=[];navigation=[];requested=0;verified=0;statuses=[]
    for child in state['children']:
        c=child_state(child);statuses.append(c['status'])
        if c.get('final_url'):
            state['final_url']=c['final_url'];state['viewport_state']=c.get('viewport_state')
        if c.get('error'):warnings.append(c['error'])
        warnings.extend(c.get('warnings',[]))
        if c.get('shortfall'):warnings.append(c['shortfall'])
        if c.get('conditional_explanation'):warnings.append(c['conditional_explanation'])
        if c.get('ordering_explanation'):warnings.append(c['ordering_explanation'])
        selected_titles={r.get('title') for r in c.get('results',[])}
        comparisons.extend({**row,'kind':child['kind'],'selected':row.get('title') in selected_titles} for row in c.get('comparison',[]))
        requested+=c.get('goal',{}).get('requested_count',c.get('goal',{}).get('result_limit',0))
        for row in c.get('papers',c.get('results',[])):
            results.append({**row,'kind':child['kind'],'source':row.get('source',c.get('source',''))})
            check=row.get('abstract_verification',row.get('inspection',{}))
            verified+=check.get('status') in ['verified','verified_html']
            if check.get('status') in ['verified','verified_html'] and check.get('visited_url'):navigation.append(check['visited_url'])
            if check.get('screenshot_path'):shots.append(check['screenshot_path'])
        if child['kind']=='research':
            for p in c.get('papers',[]):
                if not c.get('goal',{}).get('download_pdfs'):continue
                pending=p.get('pending',{})
                files.append({'id':child['id']+':'+p['arxiv_id'],'item_id':p['arxiv_id'],'kind':'research',
                    'result_url':p['abstract_url'],'result_title':p['title'],
                    'state_path':c['state_path'],'title':p['title'],'url':p.get('pdf_url'),
                    'destination':pending.get('destination',p.get('file_path','')),'folder':pending.get('folder'),
                    'max_bytes':pending.get('max_bytes',50*1024**2),'extension':'.pdf',
                    'approval_status':p['approval_status'],'download_status':p['download_status'],
                    'file_path':p.get('file_path'),'verification':p.get('download',{}).get('postcondition',{}),'error':p.get('error')})
        elif c.get('goal',{}).get('download_requested') or re.search(r'\bidentify\b',c.get('goal',{}).get('original_instruction',''),re.I):
            files.extend({**f,'id':child['id']+':'+f['id'],'item_id':f['id'],'kind':'discovery','state_path':c['state_path'],
                'approval_status':f['approval_status'] if c['goal']['download_requested'] else 'not_requested'} for f in c.get('files',[]))
    pending=sum(f['approval_status'] in ['pending','available'] for f in files)
    # Also make older saved collections readable without changing their receipts.
    selected={(r.get('abstract_url') or r.get('url','')).split('#',1)[0].rstrip('/'):(i,r) for i,r in enumerate(results,1)}
    for f in files:
        source=(f.get('result_url') or f.get('source_page') or '').split('#',1)[0].rstrip('/')
        if source in selected:
            i,row=selected[source];f.update(result_index=i,result_title=row['title'],result_url=row.get('abstract_url',row.get('url')))
        elif selected:
            f['binding_error']='File is not associated with a displayed result; it cannot be offered for approval or downloaded from this view.'
    done=sum(f['download_status']=='verified' for f in files)
    if state.get('running'):status='RUNNING'
    elif pending:status='AWAITING_APPROVAL'
    elif not results:status='FAILED' if not statuses or all(s=='FAILED' for s in statuses) else 'PARTIAL_SUCCESS'
    elif any(s not in ['SUCCESS'] for s in statuses):status='PARTIAL_SUCCESS'
    else:status='SUCCESS'
    state.update(results=results,files=files,comparisons=comparisons,warnings=list(dict.fromkeys(warnings)),screenshots=shots,status=status,navigation_history=navigation,
        summary={'requested':requested,'selected':len(results),'verified_results':verified,'downloaded_verified':done,
                 'pending':pending,'failed_files':sum(f['download_status']=='failed' for f in files)})
    return state

def save(state):
    folder=Path(state['state_path']).parent
    state['reports']={'csv':str(folder/'results.csv'),'files_csv':str(folder/'files.csv'),'json':str(folder/'state.json')}
    if state.get('comparisons'):state['reports']['comparison_csv']=str(folder/'comparison.csv')
    write_json(folder/'state.json',state)
    rows=[{**r,'url':r.get('abstract_url',r.get('url')),'date':r.get('published_date'),'authors':'; '.join(r.get('authors',[]))} for r in state.get('results',[])]
    for name,data,fields in [('results',rows,['title','source','kind','url','pdf_url','date','authors','relevance_score','stars','readme_url','download_status','file_path']),
                             ('files',state.get('files',[]),['result_index','result_title','result_url','title','url','extension','source_page','destination','approval_status','download_status','file_path','error']),
                             ('comparison',state.get('comparisons',[]),['title','kind','selected','description','formats','source_reported_bytes','listed_file_count','listed_file_bytes','complete_file_listing','github_stars','relevance_score'])]:
        with (folder/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(data)
    return state

def start(prepared,nlu,channel='chrome',headless=True,on_event=None,fixture=False):
    tasks=prepared.get('children') if prepared['kind']=='combined' else [prepared]
    notes=['Supported constraint validated against the executor: '+c for t in (tasks or []) if isinstance(t,dict) for c in t.get('validated_constraints',[])]
    notes.extend(t['normalization_note'] for t in (tasks or []) if t.get('normalization_note'))
    notes.extend('Supported aggregate constraint validated: '+c for c in prepared.get('validated_constraints',[]) if prepared['kind']=='combined')
    if any(t.get('goal',{}).get('compare_files') and t.get('goal',{}).get('resource_kind')=='dataset' for t in (tasks or [])):
        notes.append('Dataset suitability is ranked using topic and reported metadata; no measured classifier accuracy or independent scientific-quality review is claimed.')
    if prepared['kind']=='discovery':
        effective,note=normalize_document_identification(prepared)
        tasks=[effective]
        if note:notes.append(note)
    elif prepared['kind']=='combined':
        effective=[]
        for task in tasks:
            normalized,note=normalize_document_identification(task) if task['kind']=='discovery' else (task,None)
            effective.append(normalized)
            if note:notes.append(note)
        tasks=effective
    if not tasks or not 1<=len(tasks)<=4:raise ValueError('Invalid collection task count')
    if any(t['kind'] not in ['research','discovery'] for t in tasks):raise ValueError('Unsupported collection worker')
    ident=uuid.uuid4().hex;folder=RUNS/ident;folder.mkdir(parents=True,exist_ok=False)
    state={'id':ident,'state_path':str(folder/'state.json'),'trace_path':str(folder/'trace.jsonl'),
           'original_instruction':prepared['original_instruction'],'interpretation':prepared.get('interpretation'),
           'raw_bilstm_original':prepared.get('raw_bilstm_original'),'children':[],'running':True,'normalization_notes':notes}
    state['task_summaries']=[{'kind':t['kind'],'source_url':t['source_url'],
        'goal':t.get('goal',t.get('plan',{}).get('goal',{})),'candidate_count':t.get('candidate_count')} for t in tasks]
    save(refresh(state));event(state,'collection_started',on_event,tasks=len(tasks))
    for index,task in enumerate(tasks):
        event(state,'source_workflow_started',on_event,index=index+1,kind=task['kind'],source=task['source_url'])
        def progress(row):
            event(state,row['event'],on_event,workflow=index+1,detail={k:v for k,v in row.items() if k!='event'})
        try:
            if task['kind']=='research':
                result=research.start_collection(task['plan'],nlu,fixture=fixture,channel=channel,headless=headless,on_event=progress,candidate_count=task.get('candidate_count'),condition=task.get('condition'))
            else:
                result=discovery.start(task['goal'],nlu,channel=channel,headless=headless,on_event=progress,candidate_count=task.get('candidate_count'))
            state['children'].append({'id':str(index),'kind':task['kind'],'state_path':result['state_path']})
        except Exception as exc:
            state['children'].append({'id':str(index),'kind':task['kind'],'status':'FAILED','error':type(exc).__name__+': '+str(exc)})
        save(refresh(state))
        event(state,'source_workflow_finished',on_event,index=index+1,status=child_state(state['children'][-1])['status'])
    state['running']=False;save(refresh(state));event(state,'collection_finished',on_event,status=state['status'])
    return state


def normalize_document_identification(task):
    """Do not turn identification-only text into an invented format/download constraint.

    Run in the authoritative worker; retain the original Gemini decision separately
    in the collection, and disclose any changed effective constraints.
    """
    info=task.get('interpretation',{});d=info.get('decision',{})
    original=info.get('original_instruction','')
    identification=r'\b(?:identify|locate|list|return|show|provide)\b.*\b(?:files?|(?:offered\s+)?downloadable\s+documentation|documentation\s+bundles?)\b'
    if d.get('task')!='document' or not re.search(identification,original,re.I):return task,None
    if re.search(r'\b(?:download|save|prepare)\b',original,re.I):return task,None
    explicit=re.search(r'\b(?:pdf|doc|docx|txt|csv|json|zip|parquet|xlsx|pptx|rtf|odt|word|spreadsheet|archive)\b',original,re.I)
    from .gemini_interpreter import compile_decision
    from .discovery_parser import parse_discovery
    effective={**d,'download':False,'file_count':0,'formats':d['formats'] if explicit else []}
    compiled=compile_decision({**info,'decision':effective},task['source_url'])
    goal=compiled['goal']
    command=goal['original_instruction']+', identify available files'
    goal=parse_discovery(command,goal['starting_url'],goal['result_limit'],goal['inspect_pages'],goal['max_mib'],goal['allow_fallback'])
    compiled.update(goal=goal,plan=discovery.make_plan(goal))
    return compiled,'Identification-only request: show genuine file candidates without requesting download approval. Unspecified formats use supported source listings; the raw LLM decision is preserved.'

def pending_targets(state):
    """The displayed full snapshot, never model-supplied URLs or destinations."""
    return [{k:f[k] for k in ['id','kind','state_path','item_id','url','destination','max_bytes']} for f in state.get('files',[])
            if f['approval_status'] in ['pending','available'] and not f.get('binding_error')]

def batch_decide(state_path,targets,approved,user_confirmed=False,nlu=None,on_event=None,confirmation_source='explicit batch UI action'):
    if approved and user_confirmed is not True:raise ValueError('Explicit batch approval is required')
    if not targets:raise ValueError('No files selected for this batch')
    folder=Path(load(state_path)['state_path']).parent
    lock=folder/'batch.lock'
    try:stream=lock.open('x')
    except FileExistsError:raise ValueError('A batch is already processing') from None
    try:
        stream.close();state=refresh(load(state_path));current={t['id']:t for t in pending_targets(state)}
        ids=[t['id'] for t in targets]
        if len(set(ids))!=len(ids):raise ValueError('Duplicate batch targets')
        digest=hashlib.sha256(json.dumps(targets,sort_keys=True).encode()).hexdigest()
        receipts=state.setdefault('batch_decisions',[])
        prior=next((r for r in receipts if r['digest']==digest),None)
        if prior:
            if prior['approved']!=approved:raise ValueError('This batch decision was already recorded')
            if prior['status']=='completed':return save(state)
        # Validate the ENTIRE snapshot before initiating any file operation.
        for t in targets:
            if t['id'] in current:
                if t!=current[t['id']]:raise ValueError('Batch URL, destination, budget or source changed; approval must be renewed')
            elif not prior:raise ValueError('A selected file is no longer awaiting approval')
        if not prior:
            prior={'id':uuid.uuid4().hex,'digest':digest,'targets':targets,'approved':approved,
                   'confirmation_source':confirmation_source,'timestamp':datetime.now(timezone.utc).isoformat(),'status':'processing'}
            receipts.append(prior);save(state)
        event(state,'batch_approved' if approved else 'batch_rejected',on_event,batch_id=prior['id'],files=len(targets),confirmation_source=confirmation_source)
        for t in targets:
            if t['id'] not in current:continue  # Already consumed by this same recorded batch.
            event(state,'batch_file_started',on_event,id=t['id'],url=t['url'],destination=t['destination'])
            if t['kind']=='research':
                child=research.load_state(t['state_path']);p=next(p for p in child['papers'] if p['arxiv_id']==t['item_id'])
                research.decide_pdf(t['state_path'],t['item_id'],t['url'],p['pending']['folder'],approved,
                    user_confirmed=approved,nlu=nlu,on_event=lambda r:event(state,r['event'],on_event,detail=r),confirmation_source='batch '+prior['id']+': '+confirmation_source)
            else:
                discovery.decide(t['state_path'],t['item_id'],t['url'],t['destination'],approved,user_confirmed=approved,
                    confirmation_source='batch '+prior['id']+': '+confirmation_source,on_event=lambda r:event(state,r['event'],on_event,detail=r))
            save(refresh(state))
        prior['status']='completed';save(refresh(state));event(state,'batch_finished',on_event,status=state['status'])
        return state
    finally:stream.close();lock.unlink(missing_ok=True)
