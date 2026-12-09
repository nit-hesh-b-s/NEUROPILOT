"""Explicit recorded-response replays against current workers; never fresh LLM claims."""
import argparse,json,re,sys,hashlib,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.gemini_interpreter import compile_decision
from neuropilot.agent.nlu import NLU
from neuropilot.agent.collection_workflow import start
from final_gradio_verification import OUT

p=argparse.ArgumentParser();p.add_argument('--ids',required=True);p.add_argument('--source',default='acceptance_live_final');p.add_argument('--phase',default='acceptance_recorded_replays');a=p.parse_args()
cases={c['id']:c for c in json.loads((OUT/'evidence/complex_instructions_supplied.json').read_text())['cases']}
sources=json.loads((OUT/(a.source+'.json')).read_text());rows=[];nlu=NLU()
for ident in a.ids.split(','):
    old=next(r for r in sources if r['test_id']==ident)
    match=re.search(r'Diagnostic trace: (.+?trace\.jsonl)',old.get('ui_text',''))
    path=Path(match[1]) if match else OUT/(a.source+'.json')
    record=json.loads(path.read_text().splitlines()[0]) if match else {'interpretation':old['actual_interpretation'],'raw_bilstm_original':old['raw_bilstm_original']}
    info=record['interpretation']
    started=time.perf_counter();prepared=compile_decision(info,'https://www.bing.com')
    prepared.update(original_instruction=cases[ident]['instruction'],raw_bilstm_original=record['raw_bilstm_original'])
    result=start(prepared,nlu,channel='chrome')
    row={'test_id':ident,'case':cases[ident],'instruction':cases[ident]['instruction'],
         'execution_mode':'Recorded real provider response replay through corrected compiler and actual Chrome workers; NOT fresh live interpretation',
         'recorded_response_path':str(path),'recorded_response_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
         'elapsed_seconds':time.perf_counter()-started,'actual_interpretation':info,'prepared':prepared,'result':result,
         'child_states':[json.loads(Path(c['state_path']).read_text()) for c in result['children'] if c.get('state_path')]}
    rows.append(row);(OUT/(a.phase+'.json')).write_text(json.dumps(rows,indent=2),encoding='utf-8');print(ident,result['status'],result['summary'],flush=True)
