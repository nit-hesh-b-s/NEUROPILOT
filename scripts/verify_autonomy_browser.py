"""Real Chrome state, visual grounding and bounded failure checks; no secret or file downloads."""
import argparse,json,os,sys,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from playwright.sync_api import sync_playwright
from neuropilot.agent.browser_session import new_context,persist
from neuropilot.agent.grounding import Grounder
from neuropilot.agent.executor import AgentExecutor
from neuropilot.agent.nlu import NLU

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--target',default='Runners');args=parser.parse_args()
    out=ROOT/'artifacts/autonomy/browser'/uuid.uuid4().hex[:12];out.mkdir(parents=True)
    evidence={};os.environ['NEUROPILOT_BROWSER_SESSION']=uuid.uuid4().hex
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True);evidence['browser']=browser.version
        context=new_context(browser,accept_downloads=False);page=context.new_page()
        page.goto('http://127.0.0.1:8766/');page.evaluate("()=>{document.cookie='neuropilot_test=fixture_only';localStorage.setItem('synthetic_state','preserved')}")
        persist(context);context.close()
        context=new_context(browser,accept_downloads=False);page=context.new_page();page.goto('http://127.0.0.1:8766/')
        evidence['session_persistence']={'cookie_preserved':page.evaluate("document.cookie.includes('neuropilot_test=fixture_only')"),
            'local_storage_preserved':page.evaluate("localStorage.getItem('synthetic_state')==='preserved'")}
        visual={'source':'https://docs.python.org/3/library/asyncio.html','checkpoint':'original preserved YOLO; no retraining','target':args.target}
        try:
            page.goto(visual['source'],wait_until='domcontentloaded',timeout=30000)
            # Named read-only link on the current page; detector, hit-test and postcondition must agree.
            grounder=Grounder(dom_disabled=True)
            if not page.get_by_role('link',name=args.target,exact=True).count():raise ValueError('Expected visible test target is unavailable')
            choice=grounder.ground(page,'open_result',args.target,out)
            visual['selection']=choice
            href=choice.get('href','')
            if not href or not href.startswith('https://docs.python.org/'):raise ValueError('No unambiguous official documentation link grounded')
            hit=page.evaluate("p=>{let e=document.elementFromPoint(p[0],p[1]);return e?.closest('a')?.href||''}",choice['point'])
            if hit!=href:raise ValueError('Visual point does not match the validated DOM link; click refused')
            page.mouse.click(*choice['point']);page.wait_for_url(href,wait_until='domcontentloaded',timeout=20000)
            if page.url!=href:raise ValueError('Clicked link did not reach the exact expected URL')
            visual.update(status='PASS',final_url=page.url,grounding_method='yolo plus DOM hit-test before click')
        except Exception as exc:
            visual.update(status='PARTIAL',error=type(exc).__name__+': '+str(exc),click_success_claimed=False)
        page.screenshot(path=str(out/'visual_final.png'));evidence['yolo']=visual
        browser.close()
    # Actual unavailable loopback navigation. Executor limits attempts to three.
    nlu=NLU();result=AgentExecutor(nlu,browser_channel='chrome').run('Open http://127.0.0.1:59999/')
    evidence['navigation_failure']={k:result.get(k) for k in ['status','reason','retries','steps','trace_path']}
    (out/'results.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8');print(json.dumps({'evidence':str(out),**evidence}),flush=True)
if __name__=='__main__':main()
