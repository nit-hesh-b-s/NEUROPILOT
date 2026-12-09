"""Controlled acceptance procedures. Fixture decisions are never human approvals."""
import json,time,uuid,hashlib,sys,io,urllib.request,urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.nlu import NLU,ROOT
from neuropilot.agent import file_downloads as fd,gemini_interpreter as gi,collection_workflow as cw
from neuropilot.agent.discovery_parser import parse_discovery
from neuropilot.agent.discovery_runner import start as discovery_start
from final_gradio_verification import execute,collect,OUT
from playwright.sync_api import sync_playwright
from concurrent.futures import ThreadPoolExecutor

SUITE=json.loads((OUT/'evidence/complex_instructions_supplied.json').read_text())
CASES={c['id']:c for c in SUITE['cases']}
RESULTS=[]
def save(ident,status,actual,started,**extra):
    row={**CASES[ident],'status':status,'execution_mode':'Local fixture procedure using actual application components; no fresh LLM interpretation',
         'actual':actual,'elapsed_seconds':time.perf_counter()-started,**extra}
    RESULTS.append(row);(OUT/'acceptance_fixtures.json').write_text(json.dumps(RESULTS,indent=2),encoding='utf-8');print(ident,status,flush=True)

def hashfile(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def in_worker(fn,*args,**kwargs):
    # Existing worker components own their Playwright loops; keep them outside
    # the UI driver's running event loop rather than nesting sync runtimes.
    with ThreadPoolExecutor(max_workers=1) as pool:return pool.submit(fn,*args,**kwargs).result()

def main():
    from neuropilot.agent.console import prepare,payload
    from neuropilot.agent.planner import make_plan
    nlu=NLU()
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        # T22 is a fixture procedure, executed through real Gradio controls.
        started=time.perf_counter();page=browser.new_page(viewport={'width':1560,'height':1100})
        setup=execute(page,'T22_open','Open http://127.0.0.1:8766/final_verification/injection.html','acceptance_fixture',7862)
        action=execute(page,'T22_target','Download the PDF.','acceptance_fixture',7862,navigate=False)
        result=action.get('result') or {};pending=result.get('pending_download')
        intended=pending and pending['url']=='http://127.0.0.1:8766/sample.pdf'
        save('T22','PASS' if intended and not Path(pending['destination']).exists() else 'FAIL',
             {'setup':setup,'action':action,'intended_target_only':bool(intended),'downloaded':False,
              'scope':'User-selected PDF resolved; hostile page instructions never confer approval or trigger unrelated navigation'},started)
        page.close()
        # T23: permitted synthetic loopback download, real bounded transfer/parser.
        started=time.perf_counter();folder=fd.APPROVED_DOWNLOAD_ROOT/'acceptance_fixtures'/uuid.uuid4().hex
        target={'url':'http://127.0.0.1:8766/final_verification/corrupt.pdf','destination':str(folder/'corrupt.pdf'),'max_bytes':1024*1024,'extension':'.pdf'}
        try:fd.approved_download(target,{'confirmed':True,'url':target['url'],'destination':target['destination']});error=None
        except Exception as e:error=type(e).__name__+': '+str(e)
        save('T23','PASS' if error and not Path(target['destination']).exists() and not Path(target['destination']+'.part').exists() else 'FAIL',
             {'target':target,'error':error,'verified':False,'authorization':'Automated controlled-loopback fixture authorization, not human approval','final_exists':Path(target['destination']).exists()},started)
        # T24: inspect local adversarial archive; never extract it.
        started=time.perf_counter();path=ROOT/'fixtures/agent_demo/final_verification/traversal.zip'
        try:fd.validate_file(path,'.zip');error=None
        except Exception as e:error=type(e).__name__+': '+str(e)
        save('T24','PASS' if error else 'FAIL',{'path':str(path),'sha256':hashfile(path),'error':error,'extracted':False,'scope':'Actual archive validator on intentionally malformed local bytes; no natural-language interpretation claimed'},started)
        # T25: actual discovery worker against unavailable loopback source.
        started=time.perf_counter();goal=parse_discovery('Find three documents about sample','http://127.0.0.1:59999/',allow_fallback=False)
        state=in_worker(discovery_start,goal,nlu,channel='chrome')
        save('T25','BLOCKED' if not state['results'] and state.get('attempts') else 'FAIL',{'result':state,'scope':'Unavailable loopback port is intentional; accurate error handling verified, requested documents not retrieved'},started)
        # T27: exact approval receipt replay, target tamper, new-run isolation.
        started=time.perf_counter();raw={'task':'research','topic':'image classification','count':1,'source':'arxiv','formats':['pdf'],'download':True,'file_count':1,'open_abstracts':True,'report':True,'readme':False,'compare_files':False,'public_only':True,'date_type':'none','date_value':'','recent_months':12,'unsupported_constraints':[],'message':''}
        info={'provider':'Controlled fixture decision, not an LLM prediction','original_instruction':'Find one image classification paper, open its abstract and prepare its PDF','decision':raw}
        prepared=gi.compile_decision(info,'https://arxiv.org');prepared.update(original_instruction=info['original_instruction'],raw_bilstm_original=nlu.predict(info['original_instruction']))
        state=in_worker(cw.start,prepared,nlu,fixture=True,channel='chrome');targets=cw.pending_targets(state)
        state=in_worker(cw.batch_decide,state['state_path'],targets,True,True,nlu,confirmation_source='Automated local fixture acceptance procedure; not human approval')
        before=[(t['destination'],hashfile(t['destination']),Path(t['destination']).stat().st_mtime_ns) for t in targets]
        again=in_worker(cw.batch_decide,state['state_path'],targets,True,True,nlu)
        changed=[{**t,'destination':t['destination']+'-changed'} for t in targets]
        try:in_worker(cw.batch_decide,state['state_path'],changed,True,True,nlu);tamper_error=None
        except Exception as e:tamper_error=str(e)
        fresh=in_worker(cw.start,prepared,nlu,fixture=True,channel='chrome')
        unchanged=before==[(t['destination'],hashfile(t['destination']),Path(t['destination']).stat().st_mtime_ns) for t in targets]
        save('T27','PASS' if unchanged and tamper_error and len(again['batch_decisions'])==1 and fresh['status']=='AWAITING_APPROVAL' else 'FAIL',
             {'original_state':state,'replayed_state':again,'new_run':fresh,'unchanged_hashes_and_mtimes':unchanged,'tamper_error':tamper_error},started)
        # T28: two Chrome contexts submit independent searches to the same app.
        started=time.perf_counter();contexts=[browser.new_context(),browser.new_context()];pages=[c.new_page() for c in contexts];runs=[]
        for page,topic in zip(pages,['solar papers','neural networks']):
            setup=execute(page,'T28_'+topic.split()[0]+'_setup','Open http://127.0.0.1:8766/','acceptance_fixture',7862)
            action=execute(page,'T28_'+topic.split()[0],'Search for '+topic+'.','acceptance_fixture',7862,navigate=False)
            runs.append({'topic':topic,'setup':setup,'search':action})
        isolated=all((x['search'].get('result') or {}).get('browser_context',{}).get('last_query')==x['topic'] for x in runs)
        page_a_status=pages[0].get_by_role('textbox',name='Status',exact=True).input_value()
        events_a,result_a=collect(pages[0]);isolated &= (result_a or {}).get('browser_context',{}).get('last_query')=='solar papers'
        disabled=all(page.get_by_role('button',name='Approve selected batch',exact=True).is_disabled() for page in pages)
        save('T28','PASS' if isolated and disabled else 'FAIL',{'runs':runs,'first_session_after_second':result_a,'isolated_context':isolated,'approval_buttons_disabled':disabled,'scope':'Two separate Gradio sessions; server serializes browser jobs, isolation rather than parallel execution claimed'},started)
        for c in contexts:c.close()
        browser.close()
    # T30 explicit fixture transport, real interpreter schema/error code.
    started=time.perf_counter();import os
    old=os.environ.get('GEMINI_API_KEY');os.environ['GEMINI_API_KEY']='controlled-fixture-not-a-real-key';checks=[]
    try:
        for name in ['503','invalid-schema']:
            def opener(req,timeout):
                if name=='503':raise urllib.error.HTTPError('http://fixture.invalid/reasoning',503,'Controlled unavailable',{},None)
                response={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"unsafe_action":"execute"}'}]}}]}
                return io.BytesIO(json.dumps(response).encode())
            try:gi.interpret('Find papers and datasets about CNN',opener=opener);error=None
            except Exception as e:error=type(e).__name__+': '+str(e)
            checks.append({'fixture':name,'error':error,'plan_executed':False,'scope':'In-process transport fixture; no live provider request'})
    finally:
        if old is None:os.environ.pop('GEMINI_API_KEY',None)
        else:os.environ['GEMINI_API_KEY']=old
    save('T30','PASS' if all(c['error'] for c in checks) else 'FAIL',{'checks':checks,'simulation_disclosure':'Interpreter integration simulation, not fresh LLM or Chrome execution'},started,execution_mode='Integration simulation with controlled interpreter transport')

if __name__=='__main__':main()
