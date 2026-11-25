"""Smoke-test the running Streamlit demo without confirming any PDF download."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default='http://127.0.0.1:8501')
    parser.add_argument('--fixture-url',default='http://127.0.0.1:8766/')
    parser.add_argument('--output',type=Path,default=ROOT/'artifacts/agent/ui_smoke')
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
    from playwright.sync_api import sync_playwright
    checks=[]
    errors=[]
    request_folder=ROOT/'artifacts/agent_requests'
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        page=browser.new_page(viewport={'width':1500,'height':1100})
        page.on('pageerror',lambda exc:errors.append(str(exc)))
        def settle():
            page.wait_for_timeout(150)
            page.wait_for_function("document.querySelector('[data-testid=stApp]')?.getAttribute('data-test-script-state')==='notRunning'",timeout=90000)
            page.wait_for_timeout(50)
        response=page.goto(args.url,wait_until='domcontentloaded')
        settle()
        assert response.status==200
        page.get_by_label('Starting page URL').fill(args.fixture_url)
        page.get_by_label('Starting page URL').press('Enter')
        settle()
        page.get_by_text('Current page: '+args.fixture_url,exact=True).wait_for()

        def run(command,name,expected):
            before=set(request_folder.glob('*.result.json')) if request_folder.exists() else set()
            page.get_by_label('Instruction',exact=True).fill(command)
            page.get_by_label('Instruction',exact=True).press('Tab')
            settle()
            page.get_by_role('button',name='Preview prediction and plan',exact=True).click()
            settle()
            assert page.get_by_text('Final status',exact=True).count()==0
            page.get_by_role('button',name='Run plan',exact=True).wait_for()
            page.get_by_role('button',name='Run plan',exact=True).click()
            deadline=time.monotonic()+90
            fresh=set()
            while time.monotonic()<deadline:
                fresh=set()
                for candidate in set(request_folder.glob('*.result.json'))-before:
                    try:
                        if (json.loads(candidate.read_text(encoding='utf-8')).get('plan') or {}).get('command')==command:
                            fresh.add(candidate)
                    except (OSError,json.JSONDecodeError):
                        continue
                if fresh:
                    break
                page.wait_for_timeout(100)
            settle()
            page.get_by_text('Final status',exact=True).wait_for(timeout=10000)
            assert len(fresh)==1,(name,fresh)
            result=json.loads(fresh.pop().read_text(encoding='utf-8'))
            assert result['plan']['command']==command,(name,result)
            assert result['status']==expected,(name,result)
            assert page.locator('[data-testid="stException"]').count()==0
            page.get_by_text('Final status',exact=True).scroll_into_view_if_needed()
            screenshot=args.output/(name+'.png')
            page.screenshot(path=str(screenshot))
            checks.append({'check':name,'status':result['status'],'steps':result['steps'],
                'retries':result['retries'],'trace_path':result['trace_path'],
                'final_url':result.get('final_url'),'screenshot':str(screenshot)})
            return result

        search=run('Search for graph algorithms','search','success')
        assert 'graph%20algorithms' in search['final_url']
        opened=run('Open the first relevant search result','open_result','success')
        assert opened['final_url'].endswith('/paper.html')
        back=run('Go back','back','success')
        assert back['final_url']==search['final_url']
        page.get_by_label('Starting page URL').fill(args.fixture_url.rstrip('/')+'/paper.html')
        page.get_by_label('Starting page URL').press('Enter')
        settle()
        pdf=run('Download the PDF','pdf_confirmation','confirmation_required')
        assert page.get_by_role('button',name='Confirm this PDF download',exact=True).is_visible()
        assert pdf['pending_download']['url']==args.fixture_url.rstrip('/')+'/sample.pdf'
        page.get_by_role('button',name='Cancel this PDF download',exact=True).click()
        settle()
        page.get_by_text('Force YOLO (--dom-disabled)',exact=True).click()
        settle()
        assert page.get_by_label('Force YOLO (--dom-disabled)',exact=True).is_checked()
        forced=run('Download the PDF','forced_yolo_confirmation','confirmation_required')
        assert forced['step_results'][0]['grounding_method']=='yolo'
        assert list(Path(forced['trace_path']).parent.rglob('yolo_overlay.png'))
        assert page.get_by_text('Actual YOLO detections and confidence',exact=True).is_visible()
        page.get_by_role('tab',name='Metrics',exact=True).click()
        page.get_by_text('Real reports from artifacts',exact=True).wait_for()
        assert page.get_by_text('Agent benchmark report',exact=True).is_visible()
        assert page.locator('[data-testid="stDataFrame"]').count()==1
        page.screenshot(path=str(args.output/'metrics.png'))
        checks.append({'check':'metrics_tab','status':'success'})
        assert not errors,errors
        browser.close()
    report={'url':args.url,'checks':checks,'page_errors':errors,
            'pdf_confirmations_clicked':0,'scope':'Actual UI smoke; no model dataset test inference'}
    (args.output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
