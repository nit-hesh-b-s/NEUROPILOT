"""Focused native-recorder tests in Chrome. Synthetic input; never physical microphone audio."""
import argparse
import json
from pathlib import Path
import time
import wave
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--url',default='http://127.0.0.1:8502')
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    silence=ROOT/'artifacts/voice_fixtures/silence.wav'
    if not silence.exists():
        with wave.open(str(silence),'wb') as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(16000);f.writeframes(b'\0'*128000)
    rows=[]
    with sync_playwright() as p:
        for name,audio in [('recording_playback',ROOT/'artifacts/voice_fixtures/browser_local_search.wav'),
                           ('silent_recording',silence),('permission_denied',None),('missing_device',None)]:
            browser=p.chromium.launch(channel='chrome',headless=True,args=[] if audio is None else [
                '--use-fake-device-for-media-stream','--use-file-for-fake-audio-capture='+str(audio)])
            context=browser.new_context(viewport={'width':1500,'height':1100},permissions=[] if audio is None else ['microphone'])
            if name=='missing_device':
                context.add_init_script("navigator.mediaDevices.getUserMedia=()=>Promise.reject(new DOMException('Controlled missing-device simulation','NotFoundError'))")
            page=context.new_page()
            try:
                page.goto(args.url)
                page.get_by_role('button',name='Record',exact=True).wait_for()
                assert str(ROOT/'artifacts/downloads') in page.locator('body').inner_text(),'Wrong workspace server'
                if audio is None:
                    if name=='permission_denied':
                        session=context.new_cdp_session(page)
                        info=session.send('Target.getTargetInfo')['targetInfo']
                        session.send('Browser.setPermission',{'permission':{'name':'microphone'},'setting':'denied',
                            'origin':args.url,'browserContextId':info['browserContextId']})
                        assert page.evaluate("async()=>(await navigator.permissions.query({name:'microphone'})).state")=='denied'
                    page.get_by_role('button',name='Record',exact=True).click();page.wait_for_timeout(500)
                    assert page.get_by_role('button',name='Transcribe recording',exact=True).is_disabled()
                    detail={'condition':'Denied by Chrome permission system' if name=='permission_denied' else 'Explicit NotFoundError simulation; not physical absence','recording_started':False}
                else:
                    page.get_by_role('button',name='Record',exact=True).click()
                    with wave.open(str(audio)) as f: seconds=f.getnframes()/f.getframerate()
                    page.wait_for_timeout(int((seconds-0.4)*1000))
                    page.get_by_role('button',name='Stop recording',exact=True).click()
                    page.wait_for_timeout(250)
                    page.wait_for_function("document.querySelector('[data-testid=stApp]')?.getAttribute('data-test-script-state')==='notRunning'")
                    player=page.locator('audio').last
                    player.evaluate('async e=>{await e.play()}')
                    page.wait_for_timeout(250)
                    played=player.evaluate('e=>({currentTime:e.currentTime,paused:e.paused,readyState:e.readyState})')
                    assert played['currentTime']>0 and not played['paused']
                    player.evaluate('e=>e.pause()')
                    detail={'source':'Synthetic prerecorded WAV','browser_playback':played}
                    if name=='silent_recording':
                        page.get_by_role('button',name='Transcribe recording',exact=True).click()
                        page.get_by_text('No audible speech detected. Check the microphone and record again.',exact=True).wait_for()
                        assert page.get_by_role('button',name='Execute Voice Command',exact=True).is_disabled()
                        detail['silence_refused']=True
                assert page.get_by_label('Instruction',exact=True).is_editable()
                assert page.locator('[data-testid="stException"]').count()==0
                screenshot=out/(name+'.png');page.screenshot(path=str(screenshot))
                rows.append({'name':name,'status':'PASS','screenshot':str(screenshot),**detail})
            except Exception as exc:
                page.screenshot(path=str(out/(name+'_failure.png')))
                rows.append({'name':name,'status':'FAIL','error':type(exc).__name__+': '+str(exc)})
            context.close();browser.close()
    (out/'voice_edge_results.json').write_text(json.dumps({'cases':rows,'physical_microphone':'NOT TESTED'},indent=2),encoding='utf-8')
    print(json.dumps(rows))
    raise SystemExit(int(any(r['status']=='FAIL' for r in rows)))


if __name__=='__main__':
    main()
