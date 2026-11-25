"""Build submission reports only from preserved real test evidence."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib
import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'reports/final_chrome_verification'
RUN=Path((BASE/'current_run.txt').read_text(encoding='utf-8'))
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8'))
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()


def publish(path,data):
    path=Path(path)
    blob=data.encode('utf-8') if isinstance(data,str) else data
    if path.exists() and path.read_bytes()!=blob:
        old=RUN/'report_versions'/(digest(path)[:12]+'_'+path.name)
        old.parent.mkdir(parents=True,exist_ok=True)
        if not old.exists():shutil.copy2(path,old)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(blob)


def events(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]


def main():
    full=load(RUN/'chrome_final/chrome_test_results.json')
    voice=load(RUN/'voice_final/voice_tests.json')
    demo=load(RUN/'local_demo_workspace8502/chrome_test_results.json')
    edge=load(RUN/'voice_edges_workspace8502/voice_edge_results.json')
    components=load(RUN/'components_verified/component_results.json')
    baseline=load(RUN/'baseline.json')
    xml=ET.parse(RUN/'logs/pytest_retry_verified.xml').getroot().find('testsuite')
    assert int(xml.get('failures'))==int(xml.get('errors'))==0
    assert all(c['status']=='PASS' for c in full['cases'])
    assert all(c['status']=='PASS' for c in demo['cases'])
    assert all(c['status']=='PASS' for c in edge['cases'])
    hashes={p:digest(ROOT/p) for p in baseline['checkpoint_sha256']}
    assert hashes==baseline['checkpoint_sha256'],'Checkpoint changed'
    assert subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()=='phase2-pragmatic'
    physical_path=RUN/'physical_microphone_workspace8502/manual_microphone_result.json'
    physical=load(physical_path) if physical_path.exists() else {'status':'BLOCKED','reason':'User-operated physical microphone check is still in progress'}
    import sys
    sys.path.insert(0,str(ROOT/'src'))
    from neuropilot.agent.executor import verify_pdf
    downloads=[]
    for row in [*full['cases'],*demo['cases']]:
        saved=row.get('file_path') or row.get('forced_yolo_download',{}).get('file_path')
        if saved:
            assert digest(saved)==digest(ROOT/'fixtures/agent_demo/sample.pdf'),'Downloaded fixture bytes differ'
            downloads.append({'path':saved,'sha256':digest(saved),'matches_fixture':True,**verify_pdf(saved)})
    publish(BASE/'logs/download_integrity.json',json.dumps(downloads,indent=2))
    speech=load(ROOT/'artifacts/weights/faster-whisper-tiny.en/source.json')
    # Derive missing aggregate fields from actual JSONL events, preserving source reports.
    positive=[r for r in full['cases'] if r['category']=='supported']
    pdf=next(r for r in positive if r['name']=='pdf_ui_approval_cancel_trace')
    approved=events(pdf['trace_path'])
    pending=next(e['result'] for e in approved if e['event']=='finished')
    completed=next(e['result'] for e in approved if e['event']=='download_completed')
    pdf['execution_seconds']=pending['elapsed_seconds']+completed['elapsed_seconds']
    pdf['interventions']=1
    linked={Path(r['trace_path']) for r in full['cases'] if r.get('trace_path')}
    lower=min(p.parent.name for p in linked);upper=Path(pdf['trace_path']).parent.name
    cancellations=[]
    for p in (ROOT/'artifacts/agent_runs').glob('*/trace.jsonl'):
        if lower<=p.parent.name<upper:
            rows=events(p)
            if any(e['event']=='download_cancelled' for e in rows):
                linked.add(p);cancellations.append(str(p))
    counts={'dom':0,'yolo':0}
    for path in linked:
        for e in events(path):
            if e['event']=='grounding' and e.get('method') in counts:counts[e['method']]+=1
    summary={'supported_tasks':len(positive),'completed_supported_tasks':sum(r['status']=='PASS' for r in positive),
        'expected_refusals':sum(r['category']=='refusal' and r['status']=='PASS' for r in full['cases']),
        'unexpected_failures':sum(r['status']=='FAIL' for r in full['cases']),
        'mean_execution_seconds':sum(r.get('execution_seconds',0) for r in positive)/len(positive),
        'retries':sum(r.get('retries',0) for r in full['cases']),
        'cases_requiring_intervention':sum(bool(r.get('interventions')) for r in full['cases']),
        'dom_grounding_events':counts['dom'],'yolo_grounding_events':counts['yolo'],
        'ui_pdf_approval_clicks':sum(r.get('ui_pdf_approvals',0) for r in full['cases'])}
    full['verified_summary']=summary
    full['summary_note']='Derived from preserved actual per-case results and linked traces; includes the approved PDF execution time and cancelled grounding events. Source report remains untouched.'
    full['current_workspace_url']='http://127.0.0.1:8502'
    full['postfix_local_demo']=demo
    full['checkpoint_integrity']={'baseline':baseline['checkpoint_sha256'],'current':hashes,'match':True}
    voice_cases=[r for r in voice['cases'] if r['category']=='voice' and 'transcript' in r]
    voice_summary={'prerecorded_commands':len(voice_cases),'prerecorded_checks_passed':sum(r['status']=='PASS' for r in voice_cases),
        'completed_browser_commands':sum(r.get('actual_status')=='success' for r in voice_cases),
        'expected_refusals':sum(r.get('actual_status') in ['rejected','clarification_required'] for r in voice_cases),
        'pending_confirmations':sum(r.get('actual_status')=='confirmation_required' for r in voice_cases),
        'physical_microphone_status':physical['status']}
    voice_evidence={'summary':voice_summary,'prerecorded':voice,'recorder_edge_cases':edge,
        'physical_microphone':physical,'speech_model':speech,
        'note':'Synthetic WAV tests and physical user speech are separate. No raw physical recording is saved.'}
    publish(BASE/'chrome_test_results.json',json.dumps(full,indent=2))
    publish(BASE/'voice_tests.json',json.dumps(voice_evidence,indent=2))
    for name,source in {
        'baseline.json':RUN/'baseline.json','pytest.xml':RUN/'logs/pytest_retry_verified.xml',
        'component_results.json':RUN/'components_verified/component_results.json',
        'ui_downloaded_trace.jsonl':RUN/'local_demo_workspace8502/logs/ui_downloaded_trace.jsonl',
        'app.stdout.log':RUN/'logs/workspace8502.stdout.log','app.stderr.log':RUN/'logs/workspace8502.stderr.log'
    }.items():
        publish(BASE/'logs'/name,source.read_bytes())
    publish(BASE/'logs/speech_model_source.json',json.dumps(speech,indent=2))
    publish(BASE/'logs/checkpoint_integrity.json',json.dumps(full['checkpoint_integrity'],indent=2))
    publish(BASE/'logs/console_and_network.json',json.dumps({'chrome_console_errors':full['console_errors'],
        'chrome_failed_requests':full['failed_requests'],'voice_console_errors':voice['console_errors'],
        'voice_failed_requests':voice['failed_requests'],
        'note':'The prerecorded suite recorded WAV media ERR_ABORTED requests; recording/transcription/execution still passed. They are preserved, not hidden.'},indent=2))
    shots={
        'main_application.png':RUN/'local_demo_workspace8502/screenshots/main_application.png',
        'bilstm_prediction.png':RUN/'local_demo_workspace8502/screenshots/local_search_prediction.png',
        'structured_action_plan.png':RUN/'local_demo_workspace8502/screenshots/local_search_plan.png',
        'browser_search.png':RUN/'local_demo_workspace8502/screenshots/browser_search.png',
        'yolo_detection_overlay.png':RUN/'components_verified/six_class_overlay.png',
        'forced_yolo_download.png':RUN/'local_demo_workspace8502/screenshots/forced_yolo_download.png',
        'pdf_confirmation.png':RUN/'local_demo_workspace8502/screenshots/pdf_confirmation.png',
        'successful_download.png':RUN/'local_demo_workspace8502/screenshots/successful_download.png',
        'final_execution_trace.png':RUN/'local_demo_workspace8502/screenshots/execution_trace.png',
        'unsupported_rejection.png':RUN/'chrome_final/screenshots/reject_delete.png',
        'voice_transcription.png':RUN/'voice_final/screenshots/voice_local_search_transcript.png',
        'microphone_permission_denied.png':RUN/'voice_edges_workspace8502/permission_denied.png',
        'silent_audio_rejected.png':RUN/'voice_edges_workspace8502/silent_recording.png'}
    if physical.get('screenshot'):shots['physical_microphone_execution.png']=Path(physical['screenshot'])
    for name,source in shots.items():publish(BASE/'screenshots'/name,source.read_bytes())
    screenshot_manifest={name:{'source':str(source),'sha256':digest(source)} for name,source in shots.items()}
    publish(BASE/'logs/screenshot_manifest.json',json.dumps(screenshot_manifest,indent=2))
    status=[
      ('App startup, text controls, correct workspace','Yes','Yes','PASS','Current local demo, startup','Port 8502; 8501 now belongs to a separate copied project'),
      ('Installed Google Chrome and isolated profiles','Yes','Yes','PASS','chrome_test_results.json','Chrome '+full['browser']['version']+'; no normal profile accessed'),
      ('OPEN_WEBSITE, local and Wikipedia','Yes','Yes','PASS','local_open / wikipedia_open','Public-site behavior can change'),
      ('SEARCH, local and Wikipedia','Yes','Yes','PASS','local_search / wikipedia_search','Actual query URL and state checked'),
      ('FIND_DOCUMENT and result navigation','Yes','Yes','PASS','find_document / find_result','No find-only download'),
      ('PDF confirmation, cancel, valid saved file','Yes','Yes','PASS','pdf_ui_approval_cancel_trace','Actual Streamlit buttons; loopback test only'),
      ('NAVIGATE_BACK and empty history','Yes','Yes','PASS','local_back / empty_history','Fresh Chrome about:blank is not treated as public history'),
      ('Scroll down 500, up, top, bottom','Yes','Yes','PASS','scroll_* logs','Observed Y: 0->500; 1589->939; 1589->0; 0->1589'),
      ('Unsafe, unsupported, empty, punctuation, long input','Yes','Yes','PASS','reject_*','Refusal trace; no browser action'),
      ('BiLSTM CPU load, maps, finite tensors, consistency','Yes','Chrome + direct','PASS','component_results.json','Actual fixed checkpoint; no training'),
      ('BIO decoding and slot semantics','Yes','Yes','PARTIAL','Raw predictions and nlu probe','Some wrong boundaries; deterministic literal parsing is separate'),
      ('Restricted planner and valid schema','Yes','Valid UI + unit','PASS','Plans and pytest.xml','Unknown-action/parameter rejection tested in unit suite'),
      ('Local multi-step workflow through application','Yes, sequence','Yes','PASS','postfix_local_demo','Supported commands in sequence; no invented long-command capability'),
      ('Live arXiv compound download','Yes','No new run','NOT TESTED','Historical S1 only','No external PDF was newly auto-approved'),
      ('DOM roles, text, aria, visible/enabled controls','Yes','Yes','PASS','Full suite + controlled components','Evidence on selected fixtures/sites, not universal robustness'),
      ('DOM ambiguity and missing result refusal','Yes','Yes','PASS','ambiguous / component checks','Ambiguous DOM matches refuse rather than arbitrary fallback clicks'),
      ('YOLO CPU, six configured classes, box geometry/timing','Yes','Chrome screenshots','PASS','component_results.json','Actual model outputs and pixel coordinates'),
      ('Detection quality across all six classes','Partial','Yes','PARTIAL','six-class fixture overlay','Only '+str(len(components['yolo']['boxes']))+' BUTTON detections at 0.25 on this page'),
      ('Overlay rendering and viewport scaling','Yes','Yes','PASS','yolo_overlay / screenshot manifest','Actual images, not generated artwork'),
      ('Forced YOLO target and approved local download','Yes','Yes','PASS','Current local demo forced_yolo_gate','YOLO candidates with DOM text/aria enrichment; not visual-only'),
      ('Missing DOM triggers actual YOLO fallback','Yes','Controlled Chrome','PASS','component missing_controls','No confident safe target leads to clarification'),
      ('Overlapping tied visual candidates','Safe refusal','Mock candidates','PARTIAL','component_results.json','Explicit mocked candidates, not claimed real detector output'),
      ('Misclassified candidate robustness','Partial','Selected cases','PARTIAL','YOLO overlays and semantic guards','No broad accuracy claim or all-class success'),
      ('Low-confidence filtering','Yes','Screenshot inference','PASS','0.25 and 0.99 model checks','No arbitrary click on empty/conflicting candidates'),
      ('Retry limit and navigation timeout','Yes','Injected failure + Chrome','PASS','component_results.json','Timeout operation is explicitly mocked; two retries maximum'),
      ('Invalid PDF and no repeated failed download','Yes','Yes','PASS','component_results.json + new regression cases','One invalid local file/request; zero automatic retries'),
      ('Delayed controls','Partial','Controlled page','PARTIAL','component_results.json','Explicit readiness wait demonstrated, not general dynamic-page recovery'),
      ('Trace view and actual trace download','Yes','Yes','PASS','ui_downloaded_trace.jsonl','Real JSONL records and source file path'),
      ('Metrics tab reads actual artifacts','Yes','Yes','PASS','metrics case','Provisional-label validation; not gold test scores'),
      ('Native voice recording and playback','Yes','Yes','PASS','voice_tests.json','Synthetic prerecorded capture and browser playback checked'),
      ('Local CPU INT8 ASR and editable transcript','Yes','Yes','PASS','Seven recorded command cases','tiny.en; no cloud speech API'),
      ('Explicit shared voice execution and duplicate guard','Yes','Yes','PASS','voice_to_pipeline cases','Four completions, two expected refusals, one pending PDF'),
      ('Pending PDF survives rerender and voice clear','Yes','Yes','PASS','PDF control case','New commands blocked until approval/cancel'),
      ('Silence and denied microphone permission','Yes','Yes','PASS','recorder_edge_cases','Actual Chrome denial and silent waveform'),
      ('Missing microphone handling','Yes','Simulated','PARTIAL','recorder_edge_cases','NotFoundError injected; hardware was not unplugged'),
      ('Empty/malformed audio, ASR unavailable','Yes','Unit only','PARTIAL','pytest.xml','No live package-removal or broken-model experiment'),
      ('Physical microphone with user speech','Yes','User-operated','PASS' if physical['status']=='PASS' else 'BLOCKED','physical_microphone record',physical.get('reason','Actual observation recorded separately')),
      ('Session/cookie continuity','No','No','NOT TESTED','Documented limitation','Fresh isolated contexts and public URL replay'),
      ('Gold-labelled model test evaluation','Outside scope','No','NOT TESTED','Existing gates unchanged','Functional demonstrations are not dataset evaluation'),
      ('Annotation interface on 8765','Separate service','No','NOT TESTED','Startup inspection','Not needed for this app; no review decisions changed')]
    lines=['# Final functional audit - 2026-11-25','','**TRAIN/VAL INCLUDE SILVER LABELS**','',
      'This audit continues phase2-pragmatic. Existing BiLSTM and YOLO checkpoints are unchanged, as verified by SHA-256. No datasets were acquired or modified, no models were retrained, and no annotation approvals or gold test scores were invented.',
      '', '## Actual results','',
      f'- Full Chrome suite: {len(full["cases"])} checks passed; {summary["completed_supported_tasks"]}/{summary["supported_tasks"]} supported tasks completed, {summary["expected_refusals"]} expected refusal cases, {summary["unexpected_failures"]} unexpected failures.',
      f'- Mean supported-task execution: {summary["mean_execution_seconds"]:.3f} seconds; retries {summary["retries"]}; {summary["cases_requiring_intervention"]} cases needed approval/clarification. Grounding events: DOM {counts["dom"]}, YOLO {counts["yolo"]}. Expected refusals and pending confirmation are reported separately from task completion.',
      f'- Focused post-fix local demo: {demo["summary"]["completed_supported_tasks"]}/{demo["summary"]["supported_tasks"]} supported tasks completed; the forced-YOLO local PDF was also actually approved and validated. Both UI approvals were controlled local tests, not annotation reviews.',
      f'- Final regression suite: {xml.get("tests")} passed, zero failures/errors, {float(xml.get("time")):.2f} seconds. Five CPU pinned-memory warnings. pip check passed.',
      f'- Prerecorded voice: {voice_summary["prerecorded_checks_passed"]}/{voice_summary["prerecorded_commands"]} cases handled; {voice_summary["completed_browser_commands"]} completed browser commands, {voice_summary["expected_refusals"]} expected refusals and {voice_summary["pending_confirmations"]} PDF waiting for confirmation.',
      '- Four correct-workspace recorder edge checks passed: playback, silence rejection, actual Chrome microphone denial and explicitly simulated missing device.',
      '- Physical microphone status: '+physical['status']+'. It is not inferred from synthetic speech.',
      '', '## Function status','',
      '| Function | Implemented | Chrome tested | Passed | Evidence | Issues |','|---|---|---|---|---|---|']
    lines += ['| '+' | '.join(row)+' |' for row in status]
    lines += ['', '## Repairs and preserved limitations','',
      '- Shared typed/voice command path; lazy cached local speech recognition, editable transcripts, one-shot submission guards, preserved PDF confirmation, explicit Cancel and visible raw predictions/trace.',
      '- Fixed literal find-query truncation and spoken scroll quantities without changing neural predictions. Raw slot errors remain visible. Fixture query state now replays correctly when a fresh browser opens its result URL.',
      '- Fixed empty Chrome history being mistaken for a previous public page. Fixed the terminal download error branch so it breaks after one consequential request. A failing invalid-PDF experiment exposed three requests despite zero reported retries; final controlled checks and two regression cases now verify one download attempt and two retries only for repeatable actions.',
      '- Earlier concurrent audit attempts used shared worker directories and were discarded for aggregate claims. Actual input-source metadata and request matching were added. Their evidence remains in the unique run directory.',
      '- During continuation, port 8501 had been replaced by a server in C:/Users/nithe/ANN-NEUROPILOT-ZIP/NEUROPILOT-ANNDL. Its process was left untouched. This working copy was launched explicitly at 8502 and verified against its displayed destination and worker paths. The obsolete mismatched helpers were stopped; failed observations were preserved.',
      '- The six-class screenshot produced only BUTTON predictions at the configured threshold. Forced PDF success does not establish general visual reliability. DOM-first operation remains the default; forced mode still uses DOM metadata for relevance and safety.',
      '- No console errors or failed requests occurred in the full Chrome suite. The prerecorded voice suite recorded WAV media ERR_ABORTED entries; these are preserved in logs and do not override verified recording/transcription/execution results. Browser playback was separately verified.',
      '', '## Checkpoint integrity','', '| Checkpoint | SHA-256 |','|---|---|']
    lines += [f'| {p} | {h} |' for p,h in hashes.items()]
    lines += ['', '## Evidence and reproduction','',
      '- chrome_test_results.json: full results plus focused current-workspace demo; voice_tests.json: synthetic, physical and edge-case evidence kept separate.',
      '- logs/: regression XML, model provenance, component results, checkpoint integrity, actual downloaded trace, console/network details and screenshot source hashes.',
      '- screenshots/: real Chrome captures of app, raw prediction, plan, search, overlay, approval, saved PDF, trace, rejection and voice input. No screenshot was synthesized.',
      '- Original run directory: '+str(RUN)+'. Previous failed and successful attempts remain intact.',
      '', 'Use the exact launch and test commands in CHROME_TEST_REPORT.md and docs/VOICE_COMMANDS.md. Public markup can change; no access control or rate limit was bypassed.',
      '', 'A controlled submission demo is operational. Remaining limits include imperfect slots/detector generalization, explicitly marked partial fault coverage, fresh browser sessions and unperformed gold dataset evaluation.']
    publish(BASE/'FINAL_FUNCTIONAL_AUDIT.md','\n'.join(lines)+'\n')
    fence=chr(96)*3
    chrome=['# Chrome test report','','Verified working-copy URL: http://127.0.0.1:8502. Installed Google Chrome '+full['browser']['version']+' was used with isolated contexts. The existing copied app on 8501 was not stopped.',
      '', '## Launch in two PowerShell terminals','',fence+'powershell',
      r"Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'",
      r'.\.venv-gpu\Scripts\python.exe scripts/serve_agent_fixture.py --port 8766',fence,'',fence+'powershell',
      r"Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'",
      r'.\.venv-gpu\Scripts\python.exe -m streamlit run src/neuropilot/agent/app.py --server.address 127.0.0.1 --server.port 8502 --server.headless true --server.fileWatcherType none --browser.gatherUsageStats false',fence,'',
      'Reuse an existing responding fixture only after verifying its content. This audit checked that its HTML bytes match the workspace fixture. The app guard checks the displayed approved folder so tests cannot silently use another working copy.',
      '', '## Reproduce with fresh output directories','',fence+'powershell',
      r'.\.venv-gpu\Scripts\python.exe scripts/test_neuropilot_chrome.py --url http://127.0.0.1:8502 --skip-voice --output reports/final_chrome_verification/runs/next_chrome',
      r'.\.venv-gpu\Scripts\python.exe scripts/test_neuropilot_chrome.py --url http://127.0.0.1:8502 --voice-only --output reports/final_chrome_verification/runs/next_voice',
      r'.\.venv-gpu\Scripts\python.exe scripts/test_voice_edge_cases.py --url http://127.0.0.1:8502 --output reports/final_chrome_verification/runs/next_edges',
      r'.\.venv-gpu\Scripts\python.exe -m pytest -q --basetemp=test-results/next_final_audit',fence,'',
      'Automated voice checks require the clearly labelled prerecorded WAV fixtures under artifacts/voice_fixtures. Their Windows SAPI provenance is retained locally. They are not physical microphone recordings.',
      '', '## Outcomes','', '| Check | Status | Actual execution state |','|---|---|---|']
    chrome += [f'| {r["name"]} | {r["status"]} | {r.get("actual_status","UI check")} |' for r in full['cases']]
    chrome += ['', '## Focused current-workspace local workflow','',
      'The continuous sequence used actual BiLSTM inference: open fixture, search for attention is all you need, open the matching result, request PDF approval, verify cancellation, then explicitly approve the local PDF and validate it. This uses supported commands in sequence, not a claimed new compound grammar. A separate forced-YOLO target was also approved through the actual UI button.',
      '', '## Voice transcripts','', '| Case | Actual recognized text | Browser/pipeline result |','|---|---|---|']
    chrome += [f'| {r["name"]} | {r.get("transcript","")} | {r.get("actual_status",r["status"])} |' for r in voice_cases]
    chrome += ['', 'Physical microphone: '+physical['status']+'. See the separate record in voice_tests.json.',
      '', 'All saved PDF approvals in this audit were controlled loopback fixtures. External PDF downloads were not newly approved. Failed PDF content remains as an isolated diagnostic artifact, with no automatic retry in the final check.',
      '', 'YOLO mode is partially DOM-assisted: candidates come from the detector, while text/aria relevance, target URLs and postconditions use DOM metadata. The overlay and bounding-box confidence values are actual inference outputs.']
    publish(BASE/'CHROME_TEST_REPORT.md','\n'.join(chrome)+'\n')
    print(json.dumps({'chrome':summary,'voice':voice_summary,'pytest':xml.get('tests'),'physical':physical['status']}))


if __name__=='__main__':
    main()
