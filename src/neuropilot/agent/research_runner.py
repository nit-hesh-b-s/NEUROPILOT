"""Bounded collection runner, existing browser controller, sequential PDF approvals."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import time
from .nlu import ROOT
from .executor import AgentExecutor,APPROVED_DOWNLOAD_ROOT
from .planner import make_plan
from .research_planner import make_research_plan
from .research_sources.arxiv_source import ArxivSource
from .research_report import save_reports
from .trace import Trace
from .state_io import write_json

RUNS=ROOT/'artifacts/research_collections'


def load_state(path):
    path=Path(path).resolve()
    if path.name!='state.json' or path.parent.parent!=RUNS.resolve() or not re.fullmatch(r'[a-f0-9]{32}',path.parent.name):
        raise ValueError('Invalid research state path')
    return json.loads(path.read_text(encoding='utf-8'))


def save_state(state):
    directory=Path(state['state_path']).parent
    state['updated_at']=datetime.now(timezone.utc).isoformat()
    state['reports']={k:str(directory/('collection.'+k)) for k in ['csv','json','md']}
    write_json(directory/'state.json',state)
    save_reports(state,directory)
    return state


def emit(state,event,on_event=None,**fields):
    row={'timestamp':datetime.now(timezone.utc).isoformat(),'elapsed_seconds':time.perf_counter()-state.get('_started',time.perf_counter()),
         'event':event,**fields}
    with Path(state['trace_path']).open('a',encoding='utf-8') as f:f.write(json.dumps(row,default=str)+'\n')
    if on_event:on_event(row)


def refresh(state):
    papers=state['papers']
    waiting=any(p['approval_status']=='pending' for p in papers)
    incomplete=(bool(state.get('error')) or len(papers)<state.get('effective_requested_count',state['goal']['requested_count']) or
        (not state.get('condition') and len(state.get('candidate_papers',papers))<state.get('candidate_count',state['goal']['requested_count'])) or
        (state['goal']['download_pdfs'] and any(p['download_status']!='verified' for p in papers)) or any(
        p.get('error') or p['download_status'] in ['failed','unavailable','cancelled'] or
        p.get('abstract_verification',{}).get('status')=='failed' for p in papers))
    state['status']='AWAITING_APPROVAL' if waiting else ('FAILED' if not papers and state.get('error') else 'PARTIAL_SUCCESS' if incomplete or not papers else 'SUCCESS')
    for step in state['plan']['stages']:
        if step['name']=='await_per_paper_approval':step['state']='waiting' if waiting else 'completed'
        if step['name']=='download_verify_approved':step['state']='pending' if waiting else ('partial' if incomplete else 'completed')
        if step['name']=='export_collection_report':step['state']='completed'
    state['summary']={'requested':state.get('effective_requested_count',state['goal']['requested_count']),'selected':len(papers),
        'abstracts_verified':sum(p.get('abstract_verification',{}).get('status')=='verified' for p in papers),
        'approved':sum(p['approval_status']=='approved' for p in papers),
        'downloaded_verified':sum(p['download_status']=='verified' for p in papers),
        'pending':sum(p['approval_status']=='pending' for p in papers)}
    return state


def start_collection(plan,nlu,fixture=False,channel='chrome',headless=True,on_event=None,candidate_count=None,condition=None):
    # Rebuild and validate the complete plan before any source/browser operation.
    validated=make_research_plan(plan['command'],plan['goal'])
    if plan.get('workflow_type')!='research_collection' or [x['name'] for x in plan['stages']]!=[x['name'] for x in validated['stages']]:
        raise ValueError('Invalid research stage order')
    candidate_count=candidate_count or plan['goal']['requested_count']
    if condition and (set(condition)!={'minimum_candidates','otherwise'} or condition['otherwise']!='all_available' or type(condition['minimum_candidates']) is not int or not 1<=condition['minimum_candidates']<=candidate_count):raise ValueError('Invalid conditional selection')
    if not plan['goal']['requested_count']<=candidate_count<=20:raise ValueError('Invalid research candidate count')
    run_id=validated['id'];directory=RUNS/run_id;directory.mkdir(parents=True,exist_ok=False)
    trace=Trace(directory/'events')
    state={'id':run_id,'state_path':str(directory/'state.json'),'trace_path':str(trace.path),
        'original_instruction':plan['command'],'goal':plan['goal'],'plan':validated,'papers':[],
        'status':'RUNNING','source':'LOCAL FICTIONAL TEST FIXTURE' if fixture else 'arxiv',
        'browser_channel':channel,'headless':headless,'_started':time.perf_counter(),'candidate_count':candidate_count,'condition':condition}
    state['ordering_explanation']='Date filter uses initial submission dates within '+str(state['goal']['date_range'])+'. Selection order: '+state['goal']['sort_order']+'. Relevance is the recorded topic-term match score, not a scientific-quality estimate.'
    emit(state,'research_started',on_event,goal=state['goal'],source=state['source'],raw_bilstm=nlu.predict(plan['command']))
    save_state(state)
    try:
        emit(state,'search_metadata',on_event)
        result=ArxivSource(fixture=fixture).search({**state['goal'],'requested_count':candidate_count})
        state['candidate_papers']=result['papers']
        available=result['papers']
        fallback=bool(condition and len(available)<condition['minimum_candidates'])
        effective=len(available) if fallback else state['goal']['requested_count']
        state['effective_requested_count']=effective
        if fallback:state['conditional_explanation']=f"Only {len(available)} qualifying candidates in the inspected pool; below threshold {condition['minimum_candidates']}. Returning all available as requested."
        result['papers']=available[:effective]
        state['source_result']={k:v for k,v in result.items() if k!='papers'}
        state['plan']['stages'][0]['state']='completed';state['plan']['stages'][1]['state']='completed'
        emit(state,'metadata_selected',on_event,selected=len(result['papers']),retrieved=result['retrieved_count'],query_url=result['query_url'])
        agent=AgentExecutor(nlu,browser_channel=channel,headless=headless)
        for i,paper in enumerate(result['papers'],1):
            p={**paper,'approval_status':'not_requested','download_status':'not_requested','abstract_verification':{'status':'not_requested'}}
            if state['goal']['open_abstracts']:
                emit(state,'opening_abstract',on_event,paper_id=p['arxiv_id'],url=p['abstract_url'])
                p['abstract_verification']=agent.verify_research_abstract(p,directory/('paper_'+str(i)))
                if p['abstract_verification'].get('status')=='verified':state['final_url']=p['abstract_verification']['visited_url']
                emit(state,'abstract_checked',on_event,paper_id=p['arxiv_id'],verification=p['abstract_verification'])
            if state['goal']['download_pdfs']:
                if not p['pdf_url']:
                    p.update(approval_status='unavailable',download_status='unavailable',error='Source metadata provides no verified PDF URL')
                elif p['abstract_verification']['status']=='failed':
                    p.update(approval_status='unavailable',download_status='unavailable',error='Abstract verification failed; PDF not offered for approval')
                else:
                    folder=APPROVED_DOWNLOAD_ROOT/'research'/run_id
                    name=re.sub(r'[^A-Za-z0-9._-]','_',p['arxiv_id'])+'.pdf'
                    p.update(approval_status='pending',download_status='pending',
                        pending={'url':p['pdf_url'],'folder':str(folder),'plan_id':run_id,'trace_path':state['trace_path'],
                                 'destination':str((folder/name).resolve()),'max_bytes':50*1024**2,
                                 'browser_channel':channel,'grounding':{'method':'source_metadata'}})
            state['papers'].append(p);save_state(state)
        for i in [2,3]:state['plan']['stages'][i]['state']='completed'
        if len(state['papers'])<state.get('effective_requested_count',state['goal']['requested_count']):
            state['shortfall']=f"Only {len(state['papers'])} qualifying papers in the inspected candidate pool; requested {state['goal']['requested_count']}. No substitutes were invented."
        elif not condition and len(state['candidate_papers'])<candidate_count:
            state['shortfall']=f"Selected {len(state['papers'])} papers, but only {len(state['candidate_papers'])} qualifying candidates were available; requested a pool of {candidate_count}."
        refresh(state)
    except Exception as exc:
        state['status']='PARTIAL_SUCCESS' if state['papers'] else 'FAILED'
        state['error']=type(exc).__name__+': '+str(exc)
        for step in state['plan']['stages']:
            if step['state']=='pending':step['state']='not_completed'
        emit(state,'research_error',on_event,error=state['error'])
    emit(state,'research_result',on_event,status=state['status'])
    return save_state(state)


def decide_pdf(state_path,paper_id,url,folder,approved,user_confirmed=False,nlu=None,on_event=None,confirmation_source='explicit UI action'):
    state=load_state(state_path);directory=Path(state_path).parent
    lock=directory/'approval.lock'
    try:stream=lock.open('x')
    except FileExistsError as exc:raise ValueError('A download decision is already processing') from exc
    try:
        stream.close();state=load_state(state_path)
        paper=next((p for p in state['papers'] if p['arxiv_id']==paper_id),None)
        if not paper or paper['approval_status']!='pending':raise ValueError('Paper is not awaiting approval; duplicate decision refused')
        pending=paper['pending']
        if url!=pending['url'] or folder!=pending['folder']:raise ValueError('URL or destination differs from the displayed pending download')
        if approved and user_confirmed is not True:raise ValueError('Explicit per-paper PDF confirmation is required')
        if not approved:
            paper.update(approval_status='cancelled',download_status='cancelled')
            emit(state,'research_pdf_cancelled',on_event,paper_id=paper_id,url=url)
        else:
            if nlu is None:raise ValueError('NLU is required for the generated download command')
            command='Download the PDF.'
            raw=nlu.predict(command);plan=make_plan(command,raw,paper['abstract_url'])
            emit(state,'generated_browser_command',on_event,command=command,raw_bilstm=raw,plan=plan)
            if [s['action'] for s in plan['steps']]!=['download']:raise ValueError('NLU/planner did not accept the generated download action')
            # Consume before I/O; rerenders or duplicate requests cannot re-download.
            paper.update(approval_status='approved',download_status='attempting');save_state(state)
            emit(state,'research_pdf_approved',on_event,paper_id=paper_id,url=url,folder=folder,confirmation_source=confirmation_source)
            try:
                agent=AgentExecutor(nlu,download_folder=folder,browser_channel=state['browser_channel'],headless=state['headless'])
                downloaded=agent.approve_pending({**pending,'stream_download':True},confirmation_source=confirmation_source)
                downloaded['sha256']=hashlib.sha256(Path(downloaded['file_path']).read_bytes()).hexdigest()
                paper.update(download_status='verified',download=downloaded,file_path=downloaded['file_path'])
                emit(state,'research_pdf_verified',on_event,paper_id=paper_id,download=downloaded)
            except Exception as exc:
                paper.update(download_status='failed',error=type(exc).__name__+': '+str(exc))
                emit(state,'research_pdf_failed',on_event,paper_id=paper_id,error=paper['error'])
        paper.pop('pending',None);refresh(state)
        return save_state(state)
    finally:
        stream.close();lock.unlink(missing_ok=True)
