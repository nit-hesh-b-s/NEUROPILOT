"""Browser worker avoids Streamlit's Windows asyncio selector policy."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.nlu import NLU
from neuropilot.agent.executor import AgentExecutor

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--request',type=Path,required=True)
    args=p.parse_args()
    request=json.loads(args.request.read_text(encoding='utf-8'))
    action=request.get('action','run')
    if action in ['collection_start','collection_batch']:
        from neuropilot.agent.collection_workflow import start,batch_decide
        event=lambda row:print(json.dumps(row,default=str),flush=True)
        if action=='collection_start':
            result=start(request['prepared'],NLU(),channel=request.get('browser_channel','chrome'),headless=request.get('headless',True),on_event=event,fixture=request.get('fixture',False))
        else:
            result=batch_decide(request['state_path'],request['targets'],request['approved'],
                user_confirmed=request.get('user_confirmed',False),nlu=NLU() if request['approved'] else None,
                on_event=event,confirmation_source=request.get('confirmation_source','explicit batch UI action'))
    elif action in ['discovery_start','discovery_decide','discovery_finish']:
        from neuropilot.agent.discovery_runner import start,decide,finish
        event=lambda row:print(json.dumps(row,default=str),flush=True)
        if action=='discovery_start':
            result=start(request['goal'],NLU(),channel=request.get('browser_channel','chrome'),headless=request.get('headless',True),
                mode=request.get('mode','hybrid'),forced=request.get('dom_disabled',False),on_event=event)
        elif action=='discovery_decide':
            result=decide(request['state_path'],request['file_id'],request['url'],request['destination'],
                request['approved'],user_confirmed=request.get('user_confirmed',False),
                confirmation_source=request.get('confirmation_source','explicit UI action'),on_event=event)
        else:result=finish(request['state_path'])
    elif action in ['research_start','research_decide']:
        from neuropilot.agent.research_runner import start_collection,decide_pdf
        event=lambda row:print(json.dumps(row,default=str),flush=True)
        if action=='research_start':
            result=start_collection(request['plan'],NLU(),fixture=request.get('fixture',False),
                channel=request.get('browser_channel','chrome'),headless=request.get('headless',True),on_event=event)
        else:
            result=decide_pdf(request['state_path'],request['paper_id'],request['url'],request['folder'],
                request['approved'],user_confirmed=request.get('user_confirmed',False),
                nlu=NLU() if request['approved'] else None,on_event=event,confirmation_source=request.get('confirmation_source','explicit UI action'))
    elif action=='approve_download':
        if request.get('user_confirmed') is not True:
            raise ValueError('Explicit download confirmation is required')
        pending=request['pending']
        result=AgentExecutor(None,download_folder=pending['folder'],browser_channel=pending.get('browser_channel')).approve_pending(pending)
    else:
        agent=AgentExecutor(NLU(),mode=request.get('mode','hybrid'),dom_disabled=request.get('dom_disabled',False),
                            headless=request.get('headless',True),browser_channel=request.get('browser_channel'))
        result=agent.run(request['command'],current_url=request.get('current_url'),start_urls=request.get('start_urls'),input_source=request.get('input_source','typed'),viewport_state=request.get('viewport_state'),
                         on_event=lambda row:print(json.dumps(row,default=str),flush=True))
    interpretation=request.get('interpretation')
    if interpretation and action in ['research_start','discovery_start']:
        result['interpretation']=interpretation
        result['raw_bilstm_original']=request.get('raw_bilstm_original')
        result['compiled_instruction']=result.get('original_instruction',result.get('goal',{}).get('original_instruction'))
        result['original_instruction']=interpretation['original_instruction']
        with Path(result['trace_path']).open('a',encoding='utf-8') as stream:
            stream.write(json.dumps({'event':'interpreter_provenance','interpretation':interpretation,
                'raw_bilstm_original':result['raw_bilstm_original']})+'\n')
        if action=='research_start':
            from neuropilot.agent.research_runner import save_state
            save_state(result)
        else:
            from neuropilot.agent.discovery_runner import save
            save(result)
    if interpretation and action=='run':
        result.update(original_instruction=interpretation['original_instruction'],execution_command=request['command'],interpretation=interpretation,raw_bilstm_original=request.get('raw_bilstm_original'))
    Path(request['result_path']).write_text(json.dumps(result,indent=2,default=str),encoding='utf-8')

if __name__=='__main__':
    main()
