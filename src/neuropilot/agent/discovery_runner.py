"""Bounded multi-source search, inspection, explicit file decisions, persisted evidence."""
import csv
import io
import json
from pathlib import Path
import re
import time
import uuid
from urllib.parse import urlparse
from .nlu import ROOT
from .executor import AgentExecutor,APPROVED_DOWNLOAD_ROOT
from .trace import Trace
from .browser_session import new_context,persist
from .state_io import write_json
from .discovery_parser import parse_discovery
from .discovery_sources import api_search,browser_search,ranked,dataset_files,inspect_page,enrich_source,relevance
from .file_downloads import approved_download,SUPPORTED

RUNS=ROOT/'artifacts/discovery_runs'


def bind_selected_files(files,results):
    """Never substitute a file from an inspected but unselected result."""
    key=lambda url:url.split('#',1)[0].rstrip('/')
    selected={key(r['url']):(i,r) for i,r in enumerate(results,1)}
    bound=[]
    for f in files:
        match=selected.get(key(f.get('result_url') or f.get('source_page','')))
        if not match:continue
        index,row=match
        bound.append({**f,'result_url':row['url'],'result_title':row['title'],'result_index':index})
    return bound


def load(path):
    path=Path(path).resolve()
    if path.name!='state.json' or path.parent.parent!=RUNS.resolve() or not re.fullmatch(r'[a-f0-9]{32}',path.parent.name):raise ValueError('Invalid search state path')
    state=json.loads(path.read_text(encoding='utf-8'))
    if Path(state['state_path']).resolve()!=path:raise ValueError('Search state location mismatch')
    return state


def write_csv(path,rows,fields):
    with Path(path).open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(rows)


def save(state):
    folder=Path(state['state_path']).parent
    state['reports']={'results_csv':str(folder/'results.csv'),'files_csv':str(folder/'files.csv'),'json':str(folder/'state.json')}
    write_json(folder/'state.json',state)
    write_csv(folder/'results.csv',state.get('results',[]),['title','url','source','resource_type','snippet','relevance_score','term_coverage','license','readme_url','stars','file_formats','source_reported_bytes','section_headings'])
    write_csv(folder/'files.csv',state.get('files',[]),['result_index','result_title','result_url','title','url','source_page','extension','destination','approval_status','download_status','file_path','error'])
    return state


def emit(state,event,callback=None,**fields):
    row={'event':event,'elapsed_seconds':time.perf_counter()-state['_started'],**fields}
    with Path(state['trace_path']).open('a',encoding='utf-8') as f:f.write(json.dumps(row,default=str)+'\n')
    if callback:callback(row)


def refresh(state,finished=False):
    verified=sum(f.get('download_status')=='verified' for f in state['files'])
    failed=sum(f.get('download_status')=='failed' for f in state['files'])
    available=sum(f.get('approval_status')=='available' for f in state['files'])
    target=state['goal']['result_limit']
    candidate_shortfall=len(state.get('candidates',state['results']))<state.get('candidate_count',target)
    if state.get('error') and not state['results']:status='FAILED'
    elif not state['results']:status='FAILED'
    elif not state['goal']['download_requested']:
        missing_metadata=state['goal'].get('include_readme') and any(r.get('readme_status')!='found' or r.get('documentation_scan_status')!='completed' for r in state['results'])
        unvisited=any(r.get('inspection',{}).get('status') not in ['verified_html','direct_file'] for r in state['results'])
        status='PARTIAL_SUCCESS' if missing_metadata or unvisited or candidate_shortfall or state['goal']['count_explicit'] and len(state['results'])<target else 'SUCCESS'
    elif verified>=(state['goal'].get('file_limit') or len(state['files'])) and verified>0:status='PARTIAL_SUCCESS' if candidate_shortfall else 'SUCCESS'
    elif available and not finished:status='AWAITING_APPROVAL'
    else:status='PARTIAL_SUCCESS' if verified or state['results'] else 'FAILED'
    state['status']=status
    state['summary']={'results':len(state['results']),'retrieved_candidates':state.get('retrieved_candidates',0),
        'pages_inspected':state.get('pages_inspected',0),'file_options':len(state['files']),
        'verified_downloads':verified,'failed_downloads':failed,'available_files':available}
    return state


def provider_queue(goal):
    initial=goal['provider']
    if not goal['allow_fallback']:return [initial]
    if initial=='google':
        extra=['github'] if goal['resource_kind']=='project' else ['kaggle','huggingface'] if goal['resource_kind']=='dataset' else []
        return [initial]+extra+['bing','duckduckgo']
    if initial=='website':
        from urllib.parse import urlparse
        if (urlparse(goal['starting_url']).hostname or '').lower() in ['localhost','127.0.0.1','::1']:return [initial]
        return [initial,'bing','duckduckgo']
    if initial=='kaggle':return [initial,'huggingface']
    if initial=='huggingface':return [initial,'kaggle']
    if initial in ['bing','duckduckgo']:return [initial]+(['github'] if goal['resource_kind']=='project' else ['kaggle','huggingface'] if goal['resource_kind']=='dataset' else [])+([p for p in ['bing','duckduckgo'] if p!=initial])
    return [initial]


def make_plan(goal):
    checked=parse_discovery(goal['original_instruction'],goal['starting_url'],goal['result_limit'],goal['inspect_pages'],goal['max_mib'],goal['allow_fallback'])
    if checked!=goal:raise ValueError('Search goal differs from the original instruction')
    return {'workflow_type':'search_collect','goal':goal,'steps':[
        'Search the starting source; disclose any permitted fallback',
        'Rank up to 30 real candidates using title, description and topic-term matches',
        'Inspect up to '+str(goal['inspect_pages'])+' candidate pages and source file listings',
        'Display results, provenance, file types and exact download destinations',
        'Save only files you explicitly approve; validate each format',
        'Export actual results and download outcomes']}


def start(goal,nlu,channel='chrome',headless=True,mode='hybrid',forced=False,on_event=None,candidate_count=None):
    explicit_candidates=candidate_count is not None
    candidate_count=candidate_count or goal['result_limit']
    if not goal['result_limit']<=candidate_count<=10:raise ValueError('Invalid search candidate count')
    plan=make_plan(goal);ident=uuid.uuid4().hex;folder=RUNS/ident;folder.mkdir(parents=True)
    trace=Trace(folder/'events')
    state={'id':ident,'goal':goal,'plan':plan,'status':'RUNNING','state_path':str(folder/'state.json'),
        'trace_path':str(trace.path),'results':[],'files':[],'attempts':[],'warnings':[],
        'pages_inspected':0,'retrieved_candidates':0,'_started':time.perf_counter(),'candidate_count':candidate_count}
    emit(state,'discovery_started',on_event,goal=goal,raw_bilstm=nlu.predict(goal['original_instruction']))
    emit(state,'generated_search_command',on_event,command='Search for '+goal['query'],raw_bilstm=nlu.predict('Search for '+goal['query']))
    save(state)
    agent=AgentExecutor(nlu,mode=mode,dom_disabled=forced,browser_channel=channel,headless=headless)
    import os
    os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as p:
            browser=agent._launch_browser(p)
            try:
                context=new_context(browser,accept_downloads=False,viewport={'width':1440,'height':900})
                page=context.new_page();page.set_default_timeout(10000)
                state['browser']={'channel':channel,'version':browser.version,'headless':headless}
                chosen=None;best=[]
                for provider in dict.fromkeys(provider_queue(goal)):
                    emit(state,'discovery_search',on_event,provider=provider)
                    try:
                        result=api_search(provider,{**goal,'result_limit':candidate_count}) if provider in ['kaggle','github','huggingface'] else browser_search(page,goal,provider,agent,trace)
                        found=ranked(result['rows'],goal)
                        state['attempts'].append({'provider':provider,'status':'success' if found else 'no_qualifying_results',
                            'retrieved':result['retrieved'],'request_url':result['request_url'],'search_submitted':result.get('search_submitted')})
                        if result.get('search_error'):
                            state['warnings'].append(provider+': site search unavailable: '+result['search_error'])
                        if not found:continue
                        chosen=result;best=found;state['actual_provider']=provider
                        if provider=='kaggle' and goal.get('file_limit'):
                            fitting=[r for r in best if isinstance(r.get('source_reported_bytes'),int) and r['source_reported_bytes']<=goal['max_mib']*1024**2]
                            if fitting:
                                best=fitting+[r for r in best if r not in fitting]
                                state['warnings'].append('Archive selection prioritizes matching datasets whose source-reported size fits the configured '+str(goal['max_mib'])+' MiB limit. Actual transfer size is still checked.')
                        if result.get('search_submitted') is False:state['warnings'].append('The site search did not submit successfully. Results are matching links inspected on the starting page, not claimed search submissions.')
                        state['retrieved_candidates']=result['retrieved']
                        state['metadata_evidence']=result.get('metadata_evidence',{})
                        if state['metadata_evidence'].get('stale_fallback'):
                            from datetime import datetime,timezone
                            acquired=datetime.fromtimestamp(state['metadata_evidence']['fetched_at'],timezone.utc).isoformat()
                            state['warnings'].append('Live metadata request unavailable. Using official metadata previously acquired for this exact query at '+acquired+'. Live freshness is not claimed.')
                        if provider!=goal['provider']:
                            state['warnings'].append('Starting source '+goal['provider']+' did not return usable results. Used '+provider+' because search fallback is enabled.')
                        break
                    except Exception as exc:
                        error=type(exc).__name__+': '+str(exc)
                        state['attempts'].append({'provider':provider,'status':'blocked_or_failed','error':error})
                        state['warnings'].append(provider+': '+str(exc))
                        emit(state,'discovery_source_failed',on_event,provider=provider,error=error)
                if not chosen:
                    state['error']='No usable matching results from the attempted sources. Review the source errors; complete any required verification manually or choose another starting URL.'
                else:
                    if goal['resource_kind']=='project' and goal.get('compare_files'):
                        best=sorted(best[:candidate_count],key=lambda r:(r['relevance_score'],r.get('stars') or 0),reverse=True)
                    state['results']=best[:goal['result_limit']]
                    state['candidates']=best
                    emit(state,'discovery_ranked',on_event,results=len(state['results']),candidates=len(best))
                    budget=max(goal['result_limit'],min(goal['inspect_pages'],goal['result_limit']+3)) if goal.get('file_limit') else goal['inspect_pages']
                    if goal.get('include_readme') or goal.get('compare_files'):budget=min(budget,goal['result_limit'])
                    if explicit_candidates:budget=max(candidate_count,budget)
                    required_formats=goal['resource_kind']=='dataset' and goal['find_files'] and set(goal['extensions'])!={'.csv','.tsv','.json','.jsonl','.parquet','.zip','.gz'}
                    if required_formats:budget=min(20,max(budget,candidate_count*2))
                    candidates=best[:budget]
                    discovered=[]
                    for index,row in enumerate(candidates,1):
                        emit(state,'discovery_inspecting',on_event,index=index,url=row['url'])
                        if goal['find_files']:
                            try:
                                enrich_source(row,goal)
                                source_files=dataset_files(row,goal['extensions']) if row['source'] in ['Kaggle API','Hugging Face API','GitHub API'] else row.get('files',[])
                                row['supported_files']=source_files
                                if row.get('readme_status')=='found':
                                    score,coverage,matched=relevance(row,goal)
                                    row.update(relevance_score=score,term_coverage=coverage,matched_groups=matched)
                                for f in source_files:
                                    if f['extension'] in goal['extensions']:discovered.append({**f,'source':row['source'],'relevance_score':row['relevance_score'],'result_url':row['url']})
                            except Exception as exc:row['file_listing_error']=str(exc)
                        # Inspect public HTML through the existing real browser; direct files are never navigated.
                        try:
                            emit(state,'generated_open_command',on_event,command='Open '+row['url'],raw_bilstm=nlu.predict('Open '+row['url']))
                            inspected=inspect_page(page,row,goal,agent,trace,index)
                            state['pages_inspected']+=1;row['inspection']=inspected
                            row['section_headings']=inspected.get('section_headings',[])
                            if goal['resource_kind']=='document' and row['section_headings']:row['snippet']='Sections: '+'; '.join(row['section_headings'][:12])
                            if goal['find_files']:
                                for f in inspected['files']:
                                    if f['extension'] in goal['extensions']:discovered.append({**f,'source':row['source'],'relevance_score':row['relevance_score'],'result_url':row['url']})
                        except Exception as exc:row['inspection']={'status':'failed','error':str(exc)}
                        save(state)
                        if required_formats:
                            eligible_so_far=[r for r in candidates[:index] if any(f.get('extension') in goal['extensions'] for f in r.get('supported_files',[])+r.get('inspection',{}).get('files',[]))]
                            if len(eligible_so_far)>=candidate_count:
                                candidates=candidates[:index]
                                break
                    format_filter=goal['resource_kind']=='dataset' and goal['find_files'] and set(goal['extensions'])!={'.csv','.tsv','.json','.jsonl','.parquet','.zip','.gz'}
                    if format_filter:
                        eligible=[row for row in candidates if any(f.get('extension') in goal['extensions'] for f in row.get('supported_files',[])+row.get('inspection',{}).get('files',[]))]
                        state['format_exclusions']=[{'url':row['url'],'reason':'Required file format could not be verified in the inspected source listing'} for row in candidates if row not in eligible]
                        state['candidates_before_format_filter']=state.get('candidates',[])
                        state['candidates']=eligible
                        state['results']=eligible[:goal['result_limit']]
                        emit(state,'dataset_formats_filtered',on_event,eligible=len(eligible),excluded=len(state['format_exclusions']))
                    discovered=bind_selected_files(discovered,state['results'])
                    if goal.get('file_limit'):
                        within=[f for f in discovered if f.get('size_bytes') is None or int(f['size_bytes'])<=goal['max_mib']*1024**2]
                        if within:discovered=within
                        elif discovered:state['warnings'].append('Source-reported sizes exceed the configured limit; increase the size setting and preview again to download them.')
                    seen=set()
                    for f in discovered:
                        if f['url'] in seen or f['extension'] not in SUPPORTED:continue
                        seen.add(f['url']);fid=uuid.uuid4().hex[:12]
                        stem=re.sub(r'[^A-Za-z0-9._-]+','_',f['title']).strip('._')[:80] or 'document'
                        from urllib.parse import unquote
                        source_name=Path(unquote(urlparse(f['url']).path)).name
                        if source_name.lower().endswith(f['extension']):stem=re.sub(r'[^A-Za-z0-9._-]+','_',source_name)[:140]
                        if not stem.lower().endswith(f['extension']):stem+=f['extension']
                        dest=(APPROVED_DOWNLOAD_ROOT/'discovery'/ident/(fid+'_'+stem)).resolve()
                        state['files'].append({**f,'id':fid,'destination':str(dest),'max_bytes':goal['max_mib']*1024**2,
                            'approval_status':'available','download_status':'not_downloaded'})
                        if len(state['files'])>=min(30,goal.get('file_limit') or 30):break
                    for row in state['results']:
                        if row.get('file_listing_error'):state['warnings'].append(row['title']+': file listing unavailable: '+row['file_listing_error'])
                        if row.get('documentation_scan_status')=='failed':state['warnings'].append(row['title']+': documentation scan failed: '+row['documentation_scan_error'])
                    if goal.get('compare_files'):
                        state['comparison']=[{'title':r['title'],'source_reported_bytes':r.get('source_reported_bytes'),
                            'listed_file_count':r.get('listed_file_count'),'listed_file_bytes':r.get('listed_file_bytes'),
                            'formats':', '.join(r.get('file_formats',[])),'complete_file_listing':r.get('file_listing_complete',False),
                            'description':r.get('snippet',''),'github_stars':r.get('stars'),'relevance_score':r.get('relevance_score')}
                            for r in candidates if not format_filter or r in eligible]
                    if goal['download_requested'] and not state['files']:
                        state['warnings'].append('Matching results were found, but no permitted downloadable files could be verified from the inspected pages/source listings. No substitute file was invented.')
                state['final_url']=page.url
                state['viewport_state']={'url':page.url,'scroll':page.evaluate('()=>[scrollX,scrollY]')}
                refresh(state);emit(state,'discovery_result',on_event,status=state['status'],summary=state['summary'])
            finally:
                if 'context' in locals():persist(context)
                browser.close()
    except Exception as exc:
        state['error']=type(exc).__name__+': '+str(exc);refresh(state)
        emit(state,'discovery_error',on_event,error=state['error'])
    return save(state)


def decide(state_path,file_id,url,destination,approved,user_confirmed=False,confirmation_source='explicit UI action',on_event=None):
    state=load(state_path);folder=Path(state_path).parent
    lock=folder/'approval.lock'
    try:stream=lock.open('x')
    except FileExistsError as exc:raise ValueError('Another file decision is processing') from exc
    try:
        stream.close();state=load(state_path)
        f=next((f for f in state['files'] if f['id']==file_id),None)
        if not f or f['approval_status']!='available':raise ValueError('This file is not available for approval; duplicate decision refused')
        if url!=f['url'] or destination!=f['destination']:raise ValueError('URL or destination changed from the displayed pending target')
        if approved and user_confirmed is not True:raise ValueError('Explicit file confirmation is required')
        if not approved:
            f.update(approval_status='cancelled',download_status='cancelled')
            emit(state,'discovery_file_cancelled',on_event,file_id=file_id,url=url)
        else:
            f.update(approval_status='approved',download_status='attempting');save(state)
            emit(state,'discovery_file_approved',on_event,file_id=file_id,url=url,destination=destination,confirmation_source=confirmation_source)
            try:
                result=approved_download(f,{'confirmed':True,'url':url,'destination':destination})
                f.update(download_status='verified',file_path=result['file_path'],verification=result['verification'])
                emit(state,'discovery_file_verified',on_event,file_id=file_id,result=result)
            except Exception as exc:
                f.update(download_status='failed',error=type(exc).__name__+': '+str(exc))
                emit(state,'discovery_file_failed',on_event,file_id=file_id,error=f['error'])
        refresh(state)
        return save(state)
    finally:stream.close();lock.unlink(missing_ok=True)


def finish(state_path):
    state=load(state_path)
    lock=Path(state['state_path']).parent/'approval.lock'
    try:stream=lock.open('x')
    except FileExistsError as exc:raise ValueError('A file decision is still processing; finish after it completes') from exc
    try:
        stream.close();state=load(state_path)
        for f in state['files']:
            if f['approval_status']=='available':f.update(approval_status='not_selected',download_status='not_downloaded')
        refresh(state,finished=True);emit(state,'discovery_selection_finished')
        return save(state)
    finally:stream.close();lock.unlink(missing_ok=True)
