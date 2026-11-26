"""Isolated installed-Chrome tests; local downloads only unless exact URLs explicitly approved."""
import argparse,csv,hashlib,json,os,sys,time
from pathlib import Path
from urllib.parse import urlparse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from neuropilot.agent.file_downloads import validate_file
from playwright.sync_api import sync_playwright


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario',choices=['local','google','github','kaggle','huggingface'],required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    (out/'screenshots').mkdir()
    commands={
    'local':('http://127.0.0.1:8766/collect/index.html','Find files related to CNN image classification and download the available files'),
    'google':('https://www.google.com','give me the top results on MCP server projects'),
    'github':('https://github.com','Show me the top 3 results about MCP server projects'),
    'kaggle':('https://www.kaggle.com/datasets','find datasets related to Convolutional Neural networks and download the top result'),
    'huggingface':('https://huggingface.co/datasets','Find datasets about iris and download the top result')}
    start,command=commands[args.scenario];requests=ROOT/'artifacts/agent_requests'
    events=[];errors=[];network=[];state=None
    def record(name,**data):
        events.append({'check':name,'status':'PASS',**data});save();print(json.dumps(events[-1]),flush=True)
    def save():
        (out/'chrome_results.json').write_text(json.dumps({'scenario':args.scenario,'starting_url':start,'instruction':command,
            'checks':events,'page_errors':errors,'failed_requests':network,'state_path':state.get('state_path') if state else None,
            'scope':'Real installed Chrome; external file requests are not approved by this test.'},indent=2),encoding='utf-8')
    os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        context=browser.new_context(viewport={'width':1500,'height':1100},accept_downloads=True)
        page=context.new_page();page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
        page.on('requestfailed',lambda r:network.append({'url':r.url,'failure':r.failure}))
        def settle():
            page.wait_for_timeout(180)
            page.wait_for_function("document.querySelector('[data-testid=stApp]')?.getAttribute('data-test-script-state')==='notRunning'",timeout=240000)
            page.wait_for_timeout(60)
        def snapshot(name):
            path=out/'screenshots'/(name+'.png');page.screenshot(path=str(path));return str(path)
        def wait_result(before,action):
            deadline=time.monotonic()+240
            while time.monotonic()<deadline:
                for path in set(requests.glob('*.result.json'))-before:
                    try:
                        req=json.loads(path.with_name(path.name.replace('.result.json','.json')).read_text(encoding='utf-8'))
                        if req.get('action','run')!=action:continue
                        result=json.loads(path.read_text(encoding='utf-8'));settle();return result
                    except (OSError,ValueError):pass
                page.wait_for_timeout(200)
            raise TimeoutError('Missing actual worker result for '+action)
        try:
            assert page.goto('http://127.0.0.1:8502/').status==200;settle()
            assert str(ROOT/'artifacts/downloads') in page.locator('body').inner_text()
            page.get_by_label('Starting page URL',exact=True).fill(start)
            page.get_by_label('Starting page URL',exact=True).press('Enter');settle()
            # Set only the new workflow's inspection bound, leaving existing research controls intact.
            page.get_by_text('Search and download settings',exact=True).click()
            page.get_by_label('Maximum pages to inspect',exact=True).fill('2')
            page.get_by_label('Maximum pages to inspect',exact=True).press('Enter');settle()
            page.get_by_label('Instruction',exact=True).fill(command)
            page.get_by_label('Instruction',exact=True).press('Tab');settle()
            page.get_by_role('button',name='Preview prediction and plan',exact=True).click();settle()
            assert page.get_by_role('button',name='Run search and collect',exact=True).is_enabled()
            assert not page.locator('[data-testid=stException]').count()
            record('goal_preview',browser=browser.version,screenshot=snapshot('preview'))
            before=set(requests.glob('*.result.json'))
            page.get_by_role('button',name='Run search and collect',exact=True).click()
            state=wait_result(before,'discovery_start')
            assert state['status'] in ['SUCCESS','AWAITING_APPROVAL','PARTIAL_SUCCESS'],state
            assert state['results']
            assert all(r['title'] and r['url'] for r in state['results'])
            assert not page.locator('[data-testid=stException]').count()
            record('real_search_results',source=state['actual_provider'],summary=state['summary'],
                warnings=state['warnings'],screenshot=snapshot('results'))
            if args.scenario=='google':
                assert state['actual_provider']=='google' or any('fallback' in w for w in state['warnings'])
                record('starting_source_or_disclosed_fallback',attempts=state['attempts'])
            if state['files']:
                assert not any(Path(f['destination']).exists() for f in state['files'])
                assert page.get_by_role('button',name='Confirm file 1',exact=True).is_enabled()
                record('no_file_saved_before_confirmation',file_options=len(state['files']))
            if args.scenario=='local':
                trace=Path(state['trace_path']);trace_before=trace.read_bytes()
                for ext in ['.csv','.zip','.docx','.pdf']:
                    index=next(i for i,f in enumerate(state['files'],1) if f['extension']==ext)
                    f=state['files'][index-1]
                    u=urlparse(f['url'])
                    assert u.hostname=='127.0.0.1' and u.port==8766
                    before=set(requests.glob('*.result.json'))
                    page.get_by_role('button',name='Confirm file '+str(index),exact=True).click()
                    state=wait_result(before,'discovery_decide')
                    row=state['files'][index-1]
                    assert row['download_status']=='verified',row
                    checked=validate_file(row['file_path'],ext)
                    record('confirmed_fixture_'+ext[1:],file_path=row['file_path'],verification=checked)
                if any(f['approval_status']=='available' for f in state['files']):
                    page.get_by_role('button',name='Finish without more downloads',exact=True).click()
                    settle()
                    # Finish request persists state; confirm the authoritative saved result.
                    state=json.loads(Path(state['state_path']).read_text(encoding='utf-8'))
                assert state['summary']['verified_downloads']==4
                before_requests=set(requests.glob('*.result.json'))
                saved_hash=hashlib.sha256(Path(state['state_path']).read_bytes()).hexdigest()
                page.get_by_text('Show technical details',exact=True).click();settle()
                page.get_by_text('Show technical details',exact=True).click();settle()
                assert set(requests.glob('*.result.json'))==before_requests
                assert hashlib.sha256(Path(state['state_path']).read_bytes()).hexdigest()==saved_hash
                record('rerender_no_duplicate_download')
            page.get_by_role('button',name='Download search results CSV',exact=True).scroll_into_view_if_needed()
            with page.expect_download() as download:
                page.get_by_role('button',name='Download search results CSV',exact=True).click()
            path=out/'results.csv';download.value.save_as(path)
            with path.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
            assert [r['title'] for r in rows]==[r['title'] for r in state['results']]
            record('csv_matches_real_results',rows=len(rows),screenshot=snapshot('export'))
            (out/'state.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
            (out/'trace.jsonl').write_bytes(Path(state['trace_path']).read_bytes())
            assert not errors,errors
        except Exception as exc:
            events.append({'check':'test_failure','status':'FAIL','error':type(exc).__name__+': '+str(exc),'screenshot':snapshot('failure')})
            save();raise
        finally:save();browser.close()
    print('RESULT '+str(out/'chrome_results.json'),flush=True)


if __name__=='__main__':main()
