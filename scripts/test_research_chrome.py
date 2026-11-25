"""Installed Chrome UI test. Only the explicitly fictional loopback PDFs may be approved."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from urllib.parse import urlparse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from neuropilot.agent.goal_parser import EXAMPLE
from neuropilot.agent.executor import verify_pdf


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true')
    parser.add_argument('--url',default='http://127.0.0.1:8502')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    (out/'screenshots').mkdir();(out/'sample_output').mkdir()
    os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
    from playwright.sync_api import sync_playwright
    checks=[];console=[];failed=[]
    requests=ROOT/'artifacts/agent_requests'
    def save():
        (out/'chrome_results.json').write_text(json.dumps({'mode':'live_arxiv' if args.live else 'FICTIONAL_LOCAL_FIXTURE',
            'checks':checks,'console_errors':console,'failed_requests':failed,'scope':'Actual Streamlit UI in isolated installed Chrome; no external PDF approvals'},indent=2),encoding='utf-8')
    def record(name,status='PASS',**evidence):
        row={'component':name,'status':status,**evidence};checks.append(row);save();print(json.dumps(row),flush=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        context=browser.new_context(viewport={'width':1500,'height':1100},accept_downloads=True)
        page=context.new_page()
        page.on('pageerror',lambda e:console.append(str(e)))
        page.on('console',lambda m:console.append(m.text) if m.type=='error' else None)
        page.on('requestfailed',lambda r:failed.append({'url':r.url,'error':r.failure}))
        def settle():
            page.wait_for_timeout(200)
            page.wait_for_function("document.querySelector('[data-testid=stApp]')?.getAttribute('data-test-script-state')==='notRunning'",timeout=180000)
            page.wait_for_timeout(80)
        def shot(name):
            path=out/'screenshots'/(name+'.png');page.screenshot(path=str(path));return str(path)
        def worker_result(before,action):
            deadline=time.monotonic()+150
            while time.monotonic()<deadline:
                for f in set(requests.glob('*.result.json'))-before:
                    req=f.with_name(f.name.replace('.result.json','.json'))
                    try:
                        if json.loads(req.read_text(encoding='utf-8')).get('action','run')==action:
                            result=json.loads(f.read_text(encoding='utf-8'));settle();return result
                    except (OSError,ValueError):pass
                page.wait_for_timeout(200)
            raise TimeoutError('No research worker result for '+action)
        try:
            response=page.goto(args.url);settle();assert response.status==200
            assert str(ROOT/'artifacts/downloads') in page.locator('body').inner_text(),'Wrong working-copy app'
            page.get_by_label('Starting page URL',exact=True).fill('http://127.0.0.1:8766/')
            page.get_by_label('Starting page URL',exact=True).press('Enter');settle()
            source='arXiv (live)' if args.live else 'Local research fixture (fictional test data)'
            page.locator('[data-testid=stSelectbox]').filter(has=page.get_by_text('Research metadata source',exact=True)).get_by_role('combobox').click()
            page.get_by_role('option',name=source,exact=True).click();settle()
            page.get_by_label('Instruction',exact=True).fill(EXAMPLE)
            page.get_by_label('Instruction',exact=True).press('Tab');settle()
            page.get_by_role('button',name='Preview prediction and plan',exact=True).click();settle()
            assert page.get_by_text('Parsed research goal',exact=True).is_visible()
            assert page.get_by_text('Research execution plan',exact=True).is_visible()
            record('goal_and_plan',browser=browser.version,screenshot=shot('goal_plan'))
            before=set(requests.glob('*.result.json'))
            page.get_by_role('button',name='Run research collection',exact=True).click()
            state=worker_result(before,'research_start')
            assert state['goal']['requested_count']==3 and state['goal']['topic']=='CNN-based image classification'
            assert state['goal']['date_constraint']['months']==12
            assert not page.locator('[data-testid=stException]').count()
            (out/'sample_output/initial_state.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
            if state.get('error'):
                record('source_search','FAIL',error=state['error'],screenshot=shot('source_error'))
            else:
                assert state['papers'],'No actual qualifying records'
                assert state['source']==('arxiv' if args.live else 'LOCAL FICTIONAL TEST FIXTURE')
                record('source_search',selected=len(state['papers']),query_url=state['source_result']['query_url'],cached=state['source_result']['cached'])
                for paper in state['papers']:
                    v=paper['abstract_verification']
                    assert v['status']=='verified',v
                    assert v['browser']['channel']=='chrome'
                    assert v['visited_url']==paper['abstract_url']
                    assert Path(v['screenshot_path']).is_file()
                record('browser_abstracts',verified=len(state['papers']),screenshot=shot('abstracts'))
                for paper in state['papers']:
                    pending=paper.get('pending')
                    if pending:assert not list(Path(pending['folder']).glob('*.pdf'))
                record('no_download_before_approval')
                if not args.live:
                    for index,paper in enumerate(state['papers'],1):
                        u=urlparse(paper['pdf_url'])
                        assert paper['source']=='LOCAL FICTIONAL TEST FIXTURE' and u.hostname=='127.0.0.1' and u.port==8766 and u.path.startswith('/research/pdf/')
                        before=set(requests.glob('*.result.json'))
                        page.get_by_role('button',name='Confirm PDF '+str(index),exact=True).click()
                        state=worker_result(before,'research_decide')
                        item=state['papers'][index-1]
                        assert item['download_status']=='verified',item
                        checked=verify_pdf(item['file_path'])
                        assert hashlib.sha256(Path(item['file_path']).read_bytes()).hexdigest()==hashlib.sha256((ROOT/'fixtures/agent_demo/sample.pdf').read_bytes()).hexdigest()
                        record('approved_fixture_pdf_'+str(index),path=item['file_path'],pdf=checked)
                    assert state['status']=='SUCCESS' and state['summary']['downloaded_verified']==3,state
                    record('complete_local_workflow',summary=state['summary'],screenshot=shot('completed'))
                else:
                    record('external_pdf_approval','PARTIAL',reason='Not approved: no external PDF confirmation was supplied or clicked.',pending=state.get('summary',{}).get('pending',0))
            page.get_by_text('Final collection table',exact=True).scroll_into_view_if_needed()
            with page.expect_download() as download:
                page.get_by_role('button',name='Download collection CSV',exact=True).click()
            csv_path=out/'sample_output/collection.csv';download.value.save_as(csv_path)
            rows=list(csv.DictReader(csv_path.open(encoding='utf-8-sig',newline='')))
            assert [r['title'] for r in rows]==[r['title'] for r in state['papers']]
            assert [r['download_status'] for r in rows]==[r['download_status'] for r in state['papers']]
            assert [r['file_path'] for r in rows]==[r.get('file_path','') for r in state['papers']]
            (out/'sample_output/final_state.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
            (out/'sample_output/trace.jsonl').write_bytes(Path(state['trace_path']).read_bytes())
            record('csv_export',rows=len(rows),path=str(csv_path),screenshot=shot('csv_table'))
            if not args.live:
                page.get_by_label('Instruction',exact=True).fill('Scroll down 500 pixels.')
                page.get_by_label('Instruction',exact=True).press('Tab');settle()
                page.get_by_role('button',name='Preview prediction and plan',exact=True).click();settle()
                before=set(requests.glob('*.result.json'))
                page.get_by_role('button',name='Run plan',exact=True).click()
                simple=worker_result(before,'run')
                assert simple['status']=='success' and simple['prediction']['intent']=='SCROLL',simple
                assert simple['step_results'][0]['postcondition']['scroll'][1]==500
                record('existing_simple_command',trace_path=simple['trace_path'],screenshot=shot('simple_scroll'))
            assert not console,console
        except Exception as exc:
            record('unhandled_test_failure','FAIL',error=type(exc).__name__+': '+str(exc),screenshot=shot('failure'))
            raise
        finally:save();browser.close()
    print('RESULTS '+str(out/'chrome_results.json'),flush=True)


if __name__=='__main__':main()
