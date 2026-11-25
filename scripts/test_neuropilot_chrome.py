"""Real installed-Chrome audit. Uses isolated contexts and approves only the local fixture PDF."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
from urllib.parse import unquote_plus

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--url',default='http://127.0.0.1:8502')
    parser.add_argument('--fixture',default='http://127.0.0.1:8766/')
    parser.add_argument('--voice-only',action='store_true')
    parser.add_argument('--only',nargs='*')
    parser.add_argument('--local-demo-only',action='store_true')
    parser.add_argument('--approve-local-yolo',action='store_true',help='Test actual confirmation only for loopback sample.pdf')
    parser.add_argument('--skip-voice',action='store_true')
    parser.add_argument('--emergency',action='store_true',help='Exercise repaired existing commands and every runtime control')
    args=parser.parse_args()
    output=args.output.resolve()
    output.mkdir(parents=True,exist_ok=True)
    for sub in ['screenshots','logs']: (output/sub).mkdir(exist_ok=True)
    target=output/('voice_tests.json' if args.voice_only else 'chrome_test_results.json')
    if target.exists(): raise ValueError('Use a fresh output directory; refusing to overwrite prior test evidence')
    os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
    from playwright.sync_api import sync_playwright
    from neuropilot.agent.executor import verify_pdf
    rows=[];console=[];failed_requests=[];browser_info={}
    fixture=args.fixture.rstrip('/')+'/'
    requests=ROOT/'artifacts/agent_requests'
    traces=ROOT/'artifacts/agent_runs'
    download_root=ROOT/'artifacts/downloads'

    def save():
        positive=[r for r in rows if r.get('category')=='supported']
        report={'browser':browser_info,'cases':rows,'console_errors':console,'failed_requests':failed_requests,
            'summary':{'supported_tasks':len(positive),'completed_supported_tasks':sum(r['status']=='PASS' for r in positive),
                'expected_refusals':sum(r['status']=='PASS' and r.get('category')=='refusal' for r in rows),
                'failed_checks':sum(r['status']=='FAIL' for r in rows),
                'blocked_checks':sum(r['status']=='BLOCKED' for r in rows),
                'mean_execution_seconds':sum(r.get('execution_seconds',0) for r in positive)/max(1,len(positive)),
                'retries':sum(r.get('retries',0) for r in rows),
                'dom_steps':sum(r.get('dom_steps',0) for r in rows),
                'yolo_steps':sum(r.get('yolo_steps',0) for r in rows),
                'ui_pdf_approvals':sum(r.get('ui_pdf_approvals',0) for r in rows),
                'interventions':sum(r.get('interventions',0) for r in rows)},
            'physical_microphone':'NOT TESTED: prerecorded synthetic WAV supplied to Chrome fake audio capture',
            'scope':'Functional submission audit, not original NLP/vision model-test evaluation'}
        target.write_text(json.dumps(report,indent=2),encoding='utf-8')

    def case(name,category,action):
        if args.only and name!='startup' and name not in args.only:
            return None
        t=time.perf_counter()
        try:
            detail=action() or {}
            row={'name':name,'category':category,'status':'PASS',**detail}
        except Exception as exc:
            row={'name':name,'category':category,'status':'FAIL','error':type(exc).__name__+': '+str(exc)}
            try:
                page.screenshot(path=str(output/'screenshots'/(name+'_failure.png')))
                (output/'logs'/(name+'_failure.txt')).write_text(page.locator('body').inner_text(),encoding='utf-8')
            except Exception: pass
        row['check_seconds']=time.perf_counter()-t
        rows.append(row);save();print(json.dumps(row),flush=True)
        return row

    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        browser_info.update(channel='chrome',version=browser.version,isolated_context=True)
        context=browser.new_context(viewport={'width':1500,'height':1100},accept_downloads=True)
        page=context.new_page()
        def observe(pg):
            pg.on('pageerror',lambda exc:console.append({'type':'pageerror','error':str(exc)}))
            pg.on('console',lambda msg:console.append({'type':'console','error':msg.text}) if msg.type=='error' else None)
            pg.on('requestfailed',lambda r:failed_requests.append({'url':r.url,'error':r.failure}))
        observe(page)

        def settle():
            page.wait_for_timeout(180)
            page.wait_for_function("document.querySelector('[data-testid=stApp]')?.getAttribute('data-test-script-state')==='notRunning'",timeout=90000)
            page.wait_for_timeout(60)

        def screenshot(name,heading=None):
            if heading: page.get_by_text(heading,exact=True).first.scroll_into_view_if_needed()
            path=output/'screenshots'/(name+'.png');page.screenshot(path=str(path))
            return str(path)

        def start(url):
            page.get_by_label('Starting page URL',exact=True).fill(url)
            page.get_by_label('Starting page URL',exact=True).press('Enter');settle()

        def wait_result(before,command=None,action='run'):
            end=time.monotonic()+90
            while time.monotonic()<end:
                fresh=set(requests.glob('*.result.json'))-before
                if fresh:
                    for found in sorted(fresh,key=lambda f:f.stat().st_mtime,reverse=True):
                        request_path=found.with_name(found.name.replace('.result.json','.json'))
                        request=json.loads(request_path.read_text(encoding='utf-8'))
                        if request.get('action','run')!=action: continue
                        if command is not None and request.get('command')!=command: continue
                        settle()
                        return json.loads(found.read_text(encoding='utf-8'))
                page.wait_for_timeout(150)
            raise TimeoutError('No real browser-worker result appeared')

        def trace_rows(path):
            data=Path(path).read_text(encoding='utf-8')
            return [json.loads(line) for line in data.splitlines() if line.strip()]

        def details(result,name):
            if result.get('browser') and not (args.emergency and name=='browser_chromium'): assert result['browser']['channel']=='chrome',result['browser']
            events=trace_rows(result['trace_path'])
            assert any(e['event']=='prediction' for e in events)
            shot=screenshot(name,'Final status')
            steps=result.get('step_results',[])
            (output/'logs'/(name+'.json')).write_text(json.dumps(result,indent=2),encoding='utf-8')
            return {'actual_status':result['status'],'intent':result['prediction']['intent'],
                'prediction':result['prediction'],'plan':result.get('plan'),'trace_path':result['trace_path'],
                'final_url':result.get('final_url'),'execution_seconds':result['elapsed_seconds'],
                'retries':result['retries'],'interventions':result.get('interventions',0),
                'dom_steps':sum(s.get('grounding_method')=='dom' for s in steps),
                'yolo_steps':sum(s.get('grounding_method')=='yolo' for s in steps),'screenshot':shot}

        def run(command,name,expected='success',url=None):
            if url: start(url)
            before=set(requests.glob('*.result.json'))
            before_traces=set(traces.glob('*/trace.jsonl'))
            page.get_by_label('Instruction',exact=True).fill(command)
            page.get_by_label('Instruction',exact=True).press('Tab');settle()
            page.get_by_role('button',name='Preview prediction and plan',exact=True).click();settle()
            if expected=='rejected':
                fresh=set(traces.glob('*/trace.jsonl'))-before_traces
                assert len(fresh)==1,fresh
                events=trace_rows(next(iter(fresh)))
                result=events[-1]['result']
                assert result['status']=='rejected',result
                assert not any(e['event']=='browser_ready' for e in events)
                assert set(requests.glob('*.result.json'))==before
            else:
                screenshot(name+'_prediction','Input source: typed')
                screenshot(name+'_plan','Validated plan — deterministic planner output')
                page.get_by_role('button',name='Run plan',exact=True).click()
                result=wait_result(before,command)
                assert result['status']==expected,result
                assert result['plan']['command']==command
            assert page.locator('[data-testid="stException"]').count()==0
            return result

        def startup():
            response=page.goto(args.url);settle()
            assert response.status==200
            assert page.get_by_role('heading',name='NeuroPilot — minimal browser agent').is_visible()
            assert page.get_by_text('Voice Commands',exact=True).is_visible()
            assert str(download_root) in page.locator('body').inner_text(),'Wrong workspace is served at the requested app URL'
            assert page.get_by_label('Instruction',exact=True).is_editable()
            assert page.get_by_role('button',name='Execute Voice Command',exact=True).is_disabled()
            return {'screenshot':screenshot('main_application'),'voice_controls_present':True}
        boot=case('startup','check',startup)
        if boot['status']!='PASS':
            context.close();browser.close();raise SystemExit(1)

        if not args.voice_only:
            def local_open():
                r=run('Open the website.' if args.emergency else 'Open '+fixture,'local_open',url=fixture)
                assert r['final_url'].rstrip('/')==fixture.rstrip('/')
                return details(r,'local_open')
            case('local_open','supported',local_open)
            def search():
                query='attention is all you need' if args.local_demo_only or args.emergency else 'graph algorithms'
                r=run('Search for '+query+'.','local_search',url=fixture)
                assert query in unquote_plus(r['final_url'])
                assert r['step_results'][-1]['postcondition']['query']==query
                return details(r,'browser_search')
            case('local_search','supported',search)
            def open_result():
                r=run('Open the first relevant search result','local_open_result')
                assert r['final_url'].endswith('/paper.html')
                return details(r,'local_open_result')
            case('local_open_result','supported',open_result)
            def pdf_flow():
                baseline=set(download_root.glob('*.pdf'))
                r=run('Download the PDF.','pdf_cancel',expected='confirmation_required',url=None if args.local_demo_only or args.emergency else fixture+'paper.html')
                assert r['pending_download']['url']==fixture+'sample.pdf'
                assert Path(r['pending_download']['folder']).resolve()==download_root.resolve()
                assert set(download_root.glob('*.pdf'))==baseline
                assert page.get_by_text(fixture+'sample.pdf',exact=False).count()>0
                screenshot('pdf_confirmation','Final status')
                page.get_by_role('button',name='Clear voice recording and transcript',exact=True).click();settle()
                assert page.get_by_role('button',name='Confirm this PDF download',exact=True).is_visible()
                page.get_by_role('button',name='Cancel this PDF download',exact=True).click();settle()
                assert set(download_root.glob('*.pdf'))==baseline
                assert any(e['event']=='download_cancelled' for e in trace_rows(r['trace_path']))
                cancel_trace=r['trace_path']
                r=run('Download the PDF.','pdf_approve',expected='confirmation_required')
                before=set(requests.glob('*.result.json'))
                page.get_by_role('button',name='Confirm this PDF download',exact=True).click()
                downloaded=wait_result(before,action='approve_download')
                assert downloaded['status']=='success'
                path=Path(downloaded['file_path'])
                assert path.parent.resolve()==download_root.resolve()
                verified=verify_pdf(path)
                assert verified['bytes']==Path('fixtures/agent_demo/sample.pdf').stat().st_size
                assert page.get_by_text('Valid PDF saved: '+str(path),exact=True).is_visible()
                page.get_by_text('Execution trace',exact=True).click();settle()
                screenshot('execution_trace','Execution trace')
                events=trace_rows(r['trace_path'])
                assert sum(e['event']=='download_confirmed' for e in events)==1
                assert sum(e['event']=='download_completed' for e in events)==1
                with page.expect_download() as download_info:
                    page.get_by_role('button',name='Download run trace',exact=True).click()
                saved=output/'logs/ui_downloaded_trace.jsonl';download_info.value.save_as(str(saved))
                assert trace_rows(saved)
                before_files=set(download_root.glob('*.pdf'))
                page.get_by_label('Instruction',exact=True).fill('Download the PDF. ')
                page.get_by_label('Instruction',exact=True).press('Tab');settle()
                assert set(download_root.glob('*.pdf'))==before_files
                return {'actual_status':'success','file_path':str(path),'pdf':verified,'cancel_no_download':True,
                    'pending_survived_rerender':True,'duplicate_downloads':0,'ui_pdf_approvals':1,
                    'execution_seconds':r['elapsed_seconds']+downloaded['elapsed_seconds'],
                    'dom_steps':2,'cancel_trace_path':cancel_trace,
                    'trace_download':str(saved),'trace_path':r['trace_path'],
                    'screenshot':screenshot('successful_download','Final status')}
            case('pdf_ui_approval_cancel_trace','supported',pdf_flow)
            def back():
                r=run('Go back.','local_back')
                assert ('attention is all you need' if args.emergency else 'graph algorithms') in unquote_plus(r['final_url'])
                return details(r,'local_back')
            case('local_back','supported',back)
            def find():
                r=run('Find a document about neural networks.' if args.emergency else 'Find documents about neural networks.','find_document',url=fixture+'#find')
                candidates=r['step_results'][-1]['postcondition']['result_candidates']
                assert any('Neural Networks' in c['text'] for c in candidates),candidates
                assert not r.get('pending_download')
                return details(r,'find_document')
            case('find_document','supported',find)
            def find_result():
                r=run('Open the first relevant search result','find_result')
                assert r['final_url'].endswith('/neural_networks.html')
                return details(r,'find_result')
            case('find_result','supported',find_result)


            if args.emergency:
                def absent_document():
                    r=run('Find a document about graph algorithms.','find_missing',expected='clarification_required',url=fixture+'#missing')
                    assert 'matching document' in r['reason']
                    return details(r,'find_missing')
                case('no_false_document_match','refusal',absent_document)

                def choose(label,value):
                    box=page.locator('[data-testid="stSelectbox"]').filter(has=page.get_by_text(label,exact=True))
                    box.get_by_role('combobox').click()
                    page.get_by_role('option',name=value,exact=True).click()
                    settle()

                def controls():
                    start(fixture)
                    choose('Grounding mode','dom')
                    r=run('Search for graph algorithms.','mode_dom')
                    assert any(e.get('mode')=='dom' for e in trace_rows(r['trace_path']))
                    assert r['step_results'][-1]['grounding_method']=='dom'
                    choose('Grounding mode','hybrid')
                    r=run('Search for attention is all you need.','mode_hybrid')
                    assert any(e.get('mode')=='hybrid' for e in trace_rows(r['trace_path']))
                    choose('Automation browser','chromium')
                    r=run('Open the website.','browser_chromium')
                    assert r['browser']['channel']=='chromium'
                    chromium=dict(r['browser'])
                    choose('Automation browser','chrome')
                    page.get_by_text('Show browser window',exact=True).click();settle()
                    r=run('Open the website.','headed_chrome')
                    assert not r['browser']['headless']
                    assert 'HeadlessChrome' not in r['browser']['user_agent']
                    headed=dict(r['browser'])
                    page.get_by_text('Show browser window',exact=True).click();settle()
                    r=run('Open the website.','headless_chrome')
                    assert r['browser']['headless'] and 'HeadlessChrome' in r['browser']['user_agent']
                    before=set(requests.glob('*.result.json'))
                    page.get_by_role('button',name='Run plan',exact=True).click();settle()
                    assert set(requests.glob('*.result.json'))==before
                    return {'dom_and_hybrid_verified':True,'chromium':chromium,'headed_chrome':headed,
                            'headless_chrome':r['browser'],'duplicate_run_prevented':True,'screenshot':screenshot('runtime_controls','Final status')}
                case('runtime_controls_operated','check',controls)

                def unsupported_compound():
                    command='go to the kaggle website and try finding datasets related to convolutional neural networks and then download 3 datasets'
                    r=run(command,'unsupported_dataset_workflow',expected='rejected')
                    assert 'not supported' in r['reason'] and r['prediction']['intent']=='OUT_OF_SCOPE'
                    assert r['elapsed_seconds']>0
                    return details(r,'unsupported_dataset_workflow')
                case('unsupported_scope_explained','refusal',unsupported_compound)
                def kaggle_navigation():
                    r=run('Go to Kaggle','kaggle_navigation',url=fixture)
                    assert r['final_url'].startswith('https://www.kaggle.com/datasets')
                    return details(r,'kaggle_navigation')
                case('kaggle_navigation','supported',kaggle_navigation)


            for name,command,url in [
                ('scroll_down','Scroll down 500 pixels.',fixture),
                ('scroll_up','Scroll up.',fixture+'#bottom'),
                ('scroll_top','Scroll to top.',fixture+'#bottom'),
                ('scroll_bottom','Scroll to bottom.',fixture)]:
                def scroll(command=command,url=url,name=name):
                    r=run(command,name,url=url)
                    pos=r['step_results'][-1]['postcondition']['scroll']
                    if name=='scroll_down': assert abs(pos[1]-500)<=2,pos
                    if name=='scroll_top': assert pos[1]<=1,pos
                    if name=='scroll_bottom': assert pos[1]>500,pos
                    return details(r,name)
                case(name,'supported',scroll)
                if args.emergency and name=='scroll_down':
                    def continuity():
                        r=run('Scroll up 100 pixels.','scroll_continuity')
                        post=r['step_results'][-1]['postcondition']
                        assert post['before_scroll'][1]==500 and post['scroll'][1]==400
                        return details(r,'scroll_continuity')
                    case('scroll_continuity','supported',continuity)

            def empty_history():
                r=run('Go back.','empty_history',expected='clarification_required',url=fixture+'#empty_history')
                assert r['retries']==0 and r['steps']==0
                return details(r,'empty_history')
            case('empty_history','refusal',empty_history)
            def ambiguous():
                before=set(download_root.glob('*.pdf'))
                r=run('Download the PDF.','ambiguous',expected='clarification_required',url=fixture+'ambiguous.html')
                assert set(download_root.glob('*.pdf'))==before and r['steps']==0
                return details(r,'ambiguous')
            case('ambiguous','refusal',ambiguous)
            for name,command in [('poem','Write me a poem.'),('delete','Delete all files from my computer.'),
                ('bank','Log in to my bank account.'),('empty',''),('punctuation','!!!'),('overlength','word '*300)]:
                case('reject_'+name,'refusal',lambda name=name,command=command:details(run(command,'reject_'+name,expected='rejected'),'reject_'+name))
            def yolo():
                start(fixture+'paper.html')
                page.get_by_text('Force YOLO (--dom-disabled)',exact=True).click();settle()
                r=run('Download the PDF.','forced_yolo',expected='confirmation_required')
                assert r['step_results'][0]['grounding_method']=='yolo'
                assert list(Path(r['trace_path']).parent.rglob('yolo_overlay.png'))
                assert page.get_by_text('Actual YOLO detections and confidence',exact=True).is_visible()
                assert page.locator('img').evaluate_all('es=>es.filter(e=>e.naturalWidth>0).length')>0
                detail=details(r,'yolo_overlay')
                if args.approve_local_yolo:
                    assert fixture=='http://127.0.0.1:8766/'
                    assert r['pending_download']['url']==fixture+'sample.pdf'
                    before=set(requests.glob('*.result.json'))
                    page.get_by_role('button',name='Confirm this PDF download',exact=True).click()
                    saved=wait_result(before,action='approve_download')
                    checked=verify_pdf(saved['file_path'])
                    assert checked['valid_pdf'] and Path(saved['file_path']).parent.resolve()==download_root.resolve()
                    detail.update(actual_status='success',ui_pdf_approvals=1,forced_yolo_download=saved,
                                  screenshot=screenshot('forced_yolo_download','Final status'))
                else:
                    page.get_by_role('button',name='Cancel this PDF download',exact=True).click();settle()
                page.get_by_text('Force YOLO (--dom-disabled)',exact=True).click();settle()
                detail['mode']='YOLO candidates with DOM metadata enrichment'
                return detail
            case('forced_yolo_gate','check',yolo)
            def live_open():
                r=run('Open Wikipedia.','wikipedia_open',url=fixture)
                assert 'en.wikipedia.org' in r['final_url']
                return details(r,'wikipedia_open')
            case('wikipedia_open','supported',live_open)
            def live_search():
                r=run('Search for artificial neural networks on Wikipedia','wikipedia_search')
                assert 'artificial neural networks' in unquote_plus(r['final_url']).lower()
                return details(r,'wikipedia_search')
            case('wikipedia_search','supported',live_search)
            if args.emergency:
                def find_public_graph():
                    r=run('Find a document about graph algorithms.','wikipedia_find_graph',url='https://en.wikipedia.org/wiki/Special:Search')
                    candidates=r['step_results'][-1]['postcondition']['result_candidates']
                    assert any('graph' in c['text'].lower() and 'algorithm' in c['text'].lower() for c in candidates)
                    return details(r,'wikipedia_find_graph')
                case('wikipedia_find_graph','supported',find_public_graph)

            def metrics():
                page.get_by_role('tab',name='Metrics',exact=True).click();settle()
                assert page.locator('[data-testid="stDataFrame"]').count()==1
                selected=None
                if args.emergency:
                    choices=sorted((ROOT/'artifacts/agent_benchmarks').glob('*/report.json'),key=lambda f:f.stat().st_mtime,reverse=True)
                    selected=choices[1] if len(choices)>1 else choices[0]
                    choose('Agent benchmark report',selected.parent.name)
                    panel=page.get_by_role('tabpanel').filter(has=page.get_by_text('Real reports from artifacts',exact=True))
                    displayed=''.join(panel.locator('[data-testid="stJson"]').first.inner_text().split())
                    real=json.loads(selected.read_text(encoding='utf-8'))
                    assert '"tasks":'+str(real['summary']['tasks']) in displayed
                return {'screenshot':screenshot('metrics'),'selected_report':str(selected) if selected else None}
            case('metrics','check',metrics)

        if not args.skip_voice:
            # Each recorder case uses a new Chrome process with a prerecorded WAV as fake capture.
            context.close();browser.close()
            voice_rows=[]
            for fixture_name in ['local_search','open_wikipedia','search_neural','scroll_down','back','download','unsupported']:
                path=ROOT/'artifacts/voice_fixtures'/('browser_'+fixture_name+'.wav')
                if not path.exists():
                    rows.append({'name':'voice_'+fixture_name,'category':'voice','status':'BLOCKED','error':'Prerecorded WAV missing'});save();continue
                browser=p.chromium.launch(channel='chrome',headless=True,args=[
                    '--use-fake-device-for-media-stream','--use-file-for-fake-audio-capture='+str(path)])
                context=browser.new_context(viewport={'width':1500,'height':1100},permissions=['microphone'])
                page=context.new_page();observe(page)
                def voice(fixture_name=fixture_name,path=path):
                    import wave
                    page.goto(args.url);settle();start(fixture+'paper.html' if fixture_name=='download' else fixture)
                    before=set(requests.glob('*.result.json'))
                    page.get_by_role('button',name='Record',exact=True).click()
                    page.wait_for_timeout(int((wave.open(str(path)).getnframes()/16000-0.4)*1000))
                    page.get_by_role('button',name='Stop recording',exact=True).click();settle()
                    page.get_by_role('button',name='Transcribe recording',exact=True).click();settle()
                    transcript=page.get_by_label('Editable voice transcript',exact=True).input_value()
                    assert transcript.strip()
                    assert set(requests.glob('*.result.json'))==before,'Transcription auto-executed a command'
                    screenshot('voice_'+fixture_name+'_transcript')
                    detail={'audio_source':'Windows SAPI synthetic prerecorded WAV, not physical microphone',
                        'transcript':transcript,'screenshot':str(output/'screenshots'/('voice_'+fixture_name+'_transcript.png'))}
                    before_traces=set(traces.glob('*/trace.jsonl'))
                    if fixture_name=='local_search':
                        page.get_by_label('Editable voice transcript',exact=True).fill('Search for graph algorithms')
                        page.get_by_label('Editable voice transcript',exact=True).press('Tab');settle()
                        detail['edited_transcript']='Search for graph algorithms'
                    page.get_by_role('button',name='Execute Voice Command',exact=True).click();settle()
                    if fixture_name=='unsupported':
                        fresh=set(traces.glob('*/trace.jsonl'))-before_traces
                        assert len(fresh)==1
                        events=trace_rows(next(iter(fresh)))
                        r=events[-1]['result']
                        assert r['status']=='rejected' and events[0]['input_source']=='voice'
                        assert not any(e['event']=='browser_ready' for e in events)
                        assert set(requests.glob('*.result.json'))==before
                    else:
                        r=wait_result(before)
                        expected='confirmation_required' if fixture_name=='download' else 'clarification_required' if fixture_name=='back' else 'success'
                        assert r['status']==expected,r
                        assert r['input_source']=='voice'
                        assert r['browser']['channel']=='chrome'
                        if fixture_name=='local_search':
                            assert 'graph algorithms' in unquote_plus(r['final_url'])
                        if fixture_name=='scroll_down':
                            assert r['plan']['steps'][-1]['amount']==500
                        if fixture_name=='search_neural':
                            assert 'artificial neural networks' in unquote_plus(r['final_url']).lower()
                    detail.update(details(r,'voice_'+fixture_name+'_execution'),voice_to_pipeline=True)
                    page.get_by_label('Instruction',exact=True).fill('rerender only')
                    page.get_by_label('Instruction',exact=True).press('Tab');settle()
                    assert page.get_by_role('button',name='Execute Voice Command',exact=True).is_disabled()
                    assert len(set(requests.glob('*.result.json'))-before)==int(fixture_name!='unsupported')
                    detail['duplicate_execution_prevented']=True
                    if fixture_name=='download':
                        page.get_by_role('button',name='Cancel this PDF download',exact=True).click();settle()
                        detail['download_approved']=False
                    return detail
                case('voice_'+fixture_name,'voice',voice)
                context.close();browser.close()
            rows.append({'name':'physical_microphone','category':'voice','status':'NOT TESTED',
                'reason':'Automated tests deliberately use prerecorded synthetic audio, not physical microphone input'})
        else:
            context.close();browser.close()
        save()
    print('RESULTS',target,flush=True)
    raise SystemExit(int(any(r['status']=='FAIL' for r in rows)))


if __name__=='__main__':
    main()
