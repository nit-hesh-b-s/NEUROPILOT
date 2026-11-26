"""Verify the five exact user workflows individually, recording real source/browser outcomes."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'tests'))
from workflow_scenarios import SCENARIOS
from neuropilot.agent.nlu import NLU
from neuropilot.agent.goal_parser import parse_goal
from neuropilot.agent.research_planner import make_research_plan
from neuropilot.agent.research_runner import start_collection
from neuropilot.agent.discovery_parser import parse_discovery
from neuropilot.agent.discovery_runner import start
from neuropilot.agent.executor import AgentExecutor

def main():
    p=argparse.ArgumentParser();p.add_argument('--case',choices=list(SCENARIOS),required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    url,text=SCENARIOS[a.case];nlu=NLU()
    def event(e):print(json.dumps({'event':e['event'],'index':e.get('index'),'provider':e.get('provider'),'error':e.get('error')}),flush=True)
    if a.case=='arxiv':
        parsed=parse_goal(text)
        state=start_collection(make_research_plan(text,parsed['goal']),nlu,channel='chrome',on_event=event)
    elif a.case=='wikipedia':
        state=AgentExecutor(nlu,browser_channel='chrome').run(text,current_url=url,on_event=event)
    else:
        state=start(parse_discovery(text,url,inspect_pages=3),nlu,channel='chrome',on_event=event)
    (a.output/'state.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
    summary={'case':a.case,'status':state['status'],'summary':state.get('summary'),'error':state.get('error',state.get('reason')),
        'state_path':state.get('state_path'),'trace_path':state['trace_path'],'steps':state.get('steps'),
        'results':[{'title':r['title'],'readme':r.get('readme_url'),'docscan':r.get('documentation_scan_status'),'pdfs':len(r.get('documentation_files',[])),'formats':r.get('file_formats')} for r in state.get('results',[])],
        'files':[{'title':f['title'],'size':f.get('size_bytes'),'url':f['url'],'destination':f['destination']} for f in state.get('files',[])]}
    (a.output/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary),flush=True)

if __name__=='__main__':main()
