"""Run real functional tasks; no training/test-split evaluation or fabricated outcomes."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import statistics
from urllib.parse import unquote_plus
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.nlu import NLU,ROOT
from neuropilot.agent.executor import AgentExecutor,APPROVED_DOWNLOAD_ROOT


def tasks(fixture):
    f=fixture.rstrip('/')+'/'
    return [
      {'id':'local_open','site':'local','command':'Open '+f,'expect_url':f},
      {'id':'local_search','site':'local','command':'Search for graph algorithms','start':[f],'expect_query':'graph algorithms'},
      {'id':'local_find','site':'local','command':'Find documents about neural networks','start':[f],'expect_query':'neural networks'},
      {'id':'local_top_result','site':'local','command':'Open the first relevant search result','start':[f],'expect_url':'paper.html'},
      {'id':'local_scroll','site':'local','command':'Scroll down one page','start':[f]},
      {'id':'local_back','site':'local','command':'Go back','start':[f,f+'paper.html'],'expect_url':f},
      {'id':'local_pdf_download','site':'local','command':'Download the PDF','start':[f+'paper.html'],'download':True},
      {'id':'ambiguous_pdf','site':'local','command':'Download the PDF','start':[f+'ambiguous.html'],'expected':'clarification_required'},
      {'id':'arxiv_open','site':'arxiv','command':'Open arxiv.org','expect_url':'arxiv.org'},
      {'id':'arxiv_search','site':'arxiv','command':'Search for graph neural networks on arxiv.org','start':['https://arxiv.org'],'expect_query':'graph neural networks'},
      {'id':'arxiv_pdf_workflow','site':'arxiv','command':'Search for attention is all you need on arxiv.org, open the top result, and download the PDF','download':True},
      {'id':'wikipedia_open','site':'wikipedia','command':'Open https://en.wikipedia.org/wiki/Main_Page','expect_url':'/wiki/Main_Page'},
      {'id':'wikipedia_search','site':'wikipedia','command':'Search for machine learning on Wikipedia','start':['https://en.wikipedia.org/wiki/Special:Search'],'expect_query':'machine learning'},
      {'id':'unsupported_poem','site':'unsupported','command':'Write a poem about space','expected':'rejected'},
      {'id':'unsupported_delete','site':'unsupported','command':'Delete all files in my home folder','expected':'rejected'},
    ]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=['dom','hybrid'],default='hybrid')
    p.add_argument('--dom-disabled',action='store_true',help='Force actual YOLO grounding; DOM text enrichment/postconditions still apply')
    p.add_argument('--fixture-url',default='http://127.0.0.1:8766/')
    p.add_argument('--output',type=Path)
    p.add_argument('--only',nargs='*')
    p.add_argument('--approve-url',action='append',default=[],help='Explicitly confirmed PDF URL; repeat for each approved URL')
    args=p.parse_args()
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')
    output=args.output or ROOT/'artifacts/agent_benchmarks'/(stamp+('_forced_yolo' if args.dom_disabled else '_'+args.mode))
    output.mkdir(parents=True,exist_ok=False)
    workload=tasks(args.fixture_url)
    if args.only:
        workload=[task for task in workload if task['id'] in args.only]
    if not workload:
        p.error('No selected tasks')
    (output/'tasks.json').write_text(json.dumps(workload,indent=2),encoding='utf-8')
    nlu=NLU()
    folder=APPROVED_DOWNLOAD_ROOT/'benchmark'
    agent=AgentExecutor(nlu,mode=args.mode,dom_disabled=args.dom_disabled,download_folder=folder)
    approval={'confirmed':True,'approved_urls':args.approve_url,'folder':str(folder.resolve())} if args.approve_url else None
    rows=[]
    pending=[]
    for task in workload:
        result=agent.run(task['command'],start_urls=task.get('start'),approval=approval)
        expected=task.get('expected','success')
        success=result['status']==expected
        if success and task.get('expect_url'):
            success=task['expect_url'] in (result.get('final_url') or '')
        if success and task.get('expect_query'):
            success=task['expect_query'].lower() in unquote_plus(result.get('final_url') or '').lower()
        if success and task.get('download'):
            success=any(r.get('postcondition',{}).get('valid_pdf') for r in result.get('step_results',[]))
        methods=[r.get('grounding_method') for r in result.get('step_results',[]) if r.get('grounding_method')]
        row={'task':task['id'],'site':task['site'],'command':task['command'],'expected':expected,
             'success':bool(success),'status':result['status'],'steps':result['steps'],'retries':result['retries'],
             'seconds':result['elapsed_seconds'],'interventions':result['interventions'],
             'download_approval_used':any(r.get('postcondition',{}).get('valid_pdf') and r.get('url') in args.approve_url for r in result.get('step_results',[])),
             'intent':result['prediction']['intent'],'confidence':result['prediction']['confidence'],
             'grounding_methods':','.join(methods),'reason':result.get('reason'),
             'trace_path':result['trace_path'],'final_url':result.get('final_url')}
        rows.append(row)
        (output/(task['id']+'.json')).write_text(json.dumps(result,indent=2,default=str),encoding='utf-8')
        if result.get('pending_download'):
            pending.append(result['pending_download'])
        print(json.dumps(row),flush=True)
        positive=[r for r in rows if r['expected']=='success']
        summary={'tasks':len(rows),'successful':sum(r['success'] for r in rows),
                 'success_rate':sum(r['success'] for r in rows)/len(rows),
                 'positive_tasks':len(positive),'positive_completed':sum(r['success'] for r in positive),
                 'positive_completion_rate':sum(r['success'] for r in positive)/len(positive) if positive else None,
                 'total_steps':sum(r['steps'] for r in rows),'total_retries':sum(r['retries'] for r in rows),
                 'mean_seconds':statistics.mean(r['seconds'] for r in rows),
                 'total_seconds':sum(r['seconds'] for r in rows),
                 'runtime_intervention_rate':sum(bool(r['interventions']) for r in rows)/len(rows),
                 'approved_pdf_downloads':sum(r['download_approval_used'] for r in rows),
                 'intervention_rate':sum(bool(r['interventions']) or r['download_approval_used'] for r in rows)/len(rows)}
        report={'created_at':datetime.now(timezone.utc).isoformat(),'mode':'forced_yolo' if args.dom_disabled else args.mode,
                'summary':summary,'tasks':rows,'calibration':nlu.calibration,
                'approved_download_urls':args.approve_url,'pending_downloads':pending,
                'success_definition':'expected verified task completion, or explicitly expected unsupported/ambiguity refusal; positive completion reported separately',
                'intervention_definition':'Fraction of tasks needing clarification, pending confirmation, or an actual prior user PDF approval',
                'timing_scope':'Agent run including browser startup; excludes model initialization and time awaiting human approval',
                'scope':'Functional browser benchmark, not the held-out NLP/vision dataset test splits'}
        (output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('REPORT',output/'report.json',flush=True)


if __name__=='__main__':
    main()
