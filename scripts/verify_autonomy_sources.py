"""Real source/Chrome checks from explicitly test-authored structured plans, NOT Gemini evaluation.

No external download approvals are issued. Results record source errors and partial outcomes.
"""
import argparse,json,os,sys,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from neuropilot.agent.gemini_interpreter import compile_decision
from neuropilot.agent.collection_workflow import start,pending_targets
from neuropilot.agent.nlu import NLU

def decision(**kw):
    return {'task':'research','topic':'CNN medical image classification','count':5,'selection_count':3,
        'source':'auto','formats':['pdf'],'download':True,'file_count':0,'open_abstracts':True,
        'report':True,'readme':False,'compare_files':False,'public_only':True,'date_type':'recent',
        'date_value':'','recent_months':12,'unsupported_constraints':[],'message':'',**kw}

def cases():
    paper=decision(topic='image classification',count=3,selection_count=3,download=False)
    data=decision(task='dataset',topic='image classification',count=3,selection_count=3,source='auto',formats=['csv','parquet'],
        date_type='none',open_abstracts=False,download=False)
    return {
      'research':decision(),
      'dataset':decision(task='dataset',topic='sentiment analysis',count=3,selection_count=3,source='auto',formats=['csv','json','parquet'],
          date_type='none',open_abstracts=False,file_count=1,compare_files=True),
      'github':decision(task='repository',topic='Python browser automation',source='github',formats=[],date_type='none',
          download=False,open_abstracts=False,readme=True,compare_files=True),
      'documentation':decision(task='document',topic='official Python asyncio documentation',source='python_docs',count=3,selection_count=3,
          formats=[],date_type='none',download=True,open_abstracts=False,file_count=1),
      'combined':decision(task='combined',subtasks=[paper,data]),
      'conversational':decision(task='combined',subtasks=[{**paper,'topic':'recurrent neural networks','download':True},
          {**data,'topic':'recurrent neural networks','download':True,'file_count':1}]),
      'kaggle':decision(task='dataset',topic='image classification',count=2,selection_count=2,source='kaggle',formats=['zip'],
          date_type='none',download=True,file_count=1,open_abstracts=False,compare_files=True),
      'general':decision(task='general',topic='Model Context Protocol projects',count=3,selection_count=3,source='bing',formats=[],
          date_type='none',download=False,open_abstracts=False)
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--case',action='append',choices=list(cases()))
    args=parser.parse_args();out=ROOT/'artifacts/autonomy/live_sources'/uuid.uuid4().hex[:12];out.mkdir(parents=True)
    rows=[];nlu=NLU();os.environ['NEUROPILOT_BROWSER_SESSION']=uuid.uuid4().hex
    for name,d in cases().items():
        if args.case and name not in args.case:continue
        row={'case':name,'interpretation_origin':'EXPLICIT TEST-AUTHORED STRUCTURED INPUT; no Gemini request',
             'external_downloads_approved':False}
        try:
            info={'provider':row['interpretation_origin'],'original_instruction':'Source/Chrome verification: '+name,'decision':d}
            compiled={**compile_decision(info,'https://www.bing.com'),'original_instruction':info['original_instruction']}
            s=start(compiled,nlu,channel='chrome',on_event=lambda e:print(json.dumps({'case':name,'event':e['event']}),flush=True))
            row.update(status=s['status'],summary=s['summary'],state_path=s['state_path'],warnings=s['warnings'],pending_targets=pending_targets(s))
        except Exception as exc:row.update(status='FAILED',error=type(exc).__name__+': '+str(exc))
        rows.append(row);(out/'results.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
        print(json.dumps(row),flush=True)
    print(json.dumps({'evidence':str(out)}),flush=True)
if __name__=='__main__':main()
