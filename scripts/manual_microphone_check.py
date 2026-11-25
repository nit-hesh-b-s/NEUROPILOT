"""User-operated physical microphone check in an isolated visible Chrome context."""
import argparse,json,time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--url',default='http://127.0.0.1:8502');args=p.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    requests=ROOT/'artifacts/agent_requests';before=set(requests.glob('*.result.json'))
    with sync_playwright() as w:
        browser=w.chromium.launch(channel='chrome',headless=False)
        context=browser.new_context(viewport={'width':1440,'height':1000},permissions=['microphone'])
        page=context.new_page()
        page.goto(args.url)
        start=page.get_by_label('Starting page URL',exact=True)
        start.fill('http://127.0.0.1:8766/');start.press('Enter')
        page.get_by_text('Voice Commands',exact=True).wait_for()
        assert str(ROOT/'artifacts/downloads') in page.locator('body').inner_text(),'Wrong working copy served by app'
        page.get_by_text('Voice Commands',exact=True).scroll_into_view_if_needed()
        page.screenshot(path=str(out/'physical_ready.png'))
        print('READY: waiting for actual user recording, transcription and explicit Execute Voice Command',flush=True)
        deadline=time.monotonic()+600
        observed={}
        while time.monotonic()<deadline and browser.is_connected() and context.pages:
            for result_file in set(requests.glob('*.result.json'))-before:
                result=json.loads(result_file.read_text(encoding='utf-8'))
                if result.get('input_source')!='voice':continue
                page.wait_for_function("document.querySelector('[data-testid=stApp]')?.getAttribute('data-test-script-state')==='notRunning'",timeout=90000)
                transcript=page.get_by_label('Editable voice transcript',exact=True).input_value()
                recognized=[t for t in page.locator('[data-testid="stMarkdownContainer"]').all_inner_texts() if t.startswith('Recognized text:')]
                if not recognized: continue
                page.get_by_text('Final status',exact=True).scroll_into_view_if_needed()
                page.screenshot(path=str(out/'physical_execution.png'))
                evidence={'status':'PASS' if result['status']=='success' else 'PARTIAL',
                    'app_url':args.url,'workspace':str(ROOT),'audio_source':'Physical microphone; user operated native recorder and explicit Execute button',
                    'fake_media_flags':False,'isolated_profile':True,'browser':{'channel':'chrome','version':browser.version},
                    'recognized_text':recognized,'edited_transcript':transcript,'result_file':str(result_file),
                    'result':result,'raw_microphone_audio_saved':False,
                    'screenshot':str(out/'physical_execution.png')}
                (out/'manual_microphone_result.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
                print('COMPLETED',json.dumps({'status':evidence['status'],'command':transcript,'trace':result['trace_path']}),flush=True)
                # Keep the isolated demonstration visible for the user to inspect.
                while browser.is_connected() and context.pages:
                    try: page.wait_for_timeout(1000)
                    except Exception: break
                return
            try:
                observed={'editable_transcript':page.get_by_label('Editable voice transcript',exact=True).input_value()}
                page.wait_for_timeout(500)
            except Exception: break
        (out/'manual_microphone_result.json').write_text(json.dumps({'status':'BLOCKED','reason':'No completed physical-microphone execution observed within the manual window','observed':observed},indent=2),encoding='utf-8')
        browser.close()


if __name__=='__main__':
    main()
