# Emergency application repair report

Verified on 25 November 2026. Branch: phase2-pragmatic. Original workspace: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL.

The supported browser workflow works in installed Google Chrome. Final-source continuous workflow: open local fixture -> search -> open matching document -> cancel/confirm PDF -> verified download -> back, using actual Streamlit UI controls.

Recovery checkpoint d414949c958adb37dee8ba8ecb44dec3a68fdc58 preserves unfinished work. Commit 1b41b7d parks that extension to honor the emergency instruction to add no features. Original datasets, split assignments, approval policy and production checkpoints were preserved. No production model was retrained or downloaded. Existing pytest ML tests use tiny synthetic temporary fixtures, not production training or original test-set evaluation.

## Repair and verification table

| Function | Initial status | Fix | Final status | Evidence |
|---|---|---|---|---|
| Startup and working copy | PARTIAL: 8501 serves another copied repository | Run original absolute app path on 8502; leave 8501 untouched | PASS: HTML, health, fixture, worker and UI | logs/service_health.json; screenshots/application.png |
| Open the website | FAIL: ignored current URL despite accepted intent | Resolve existing deictic command against current context | PASS: actual local navigation | logs/chrome_release_results.json |
| Find with a/the | FAIL: missing QUERY slot led to clarification | Preserve explicit topic inside accepted intent | PASS: matching neural-networks fixture result | screenshots/find_document.png |
| Verify found document | FAIL: unrelated Attention result claimed for graph query | Require matching title/candidate for FIND_DOCUMENT | PASS: no local graph match asks for clarification | logs/chrome_results.json, no_false_document_match |
| Wikipedia exact match | FAIL: highlighted Graph algorithms link omitted | Include .mw-search-exists in extraction and grounding | PASS: original public command finds actual matching link | screenshots/wikipedia_find_before.png; screenshots/wikipedia_find_after.png |
| Kaggle navigation | FAIL: https://Kaggle generated | Resolve website alias to https://www.kaggle.com/datasets | PASS: real navigation | screenshots/kaggle_navigation.png |
| Three-dataset request | PARTIAL: raw OUT_OF_SCOPE, generic feedback | Preserve rejection with explicit scope explanation | PARTIAL: multiple dataset downloads remain unsupported | screenshots/unsupported_request.png; logs/user_failure_trace.jsonl |
| Search submission | FAIL: pre-existing body query allowed false success | Require changed URL/body or already verified results | PASS: actual submission; no-op regression refuses | logs/emergency_latest.xml; screenshots/search.png |
| Search input | FAIL: Username field selected without search semantics | Require search type/role/name/label evidence | PASS: unrelated login form refused | logs/emergency_latest.xml |
| Scroll state | FAIL: worker reset viewport each command | Pass URL-scoped viewport state through app/worker/executor | PASS: 500 down then 100 up reaches 400 | screenshots/scroll_continuity.png |
| Back | Required actual verification | Exercise existing history behavior | PASS: returns to prior URL; empty history clarifies | logs/chrome_release_results.json; logs/chrome_results.json |
| Preview, Run, step log, duplicates | Required operation, not visibility | Clear stale-input caption; retain duplicate guard | PASS: real worker invoked, no duplicate Run | logs/chrome_final_smoke_results.json |
| Browser, mode, window controls | Required actual effects | Record UA/headless state; operate each control | PASS: DOM/hybrid, Chrome/Chromium, headed/headless | screenshots/runtime_controls.png; logs/chrome_final_smoke_results.json |
| PDF approval, cancel, trace export | Required complete workflow | Preserve explicit URL/folder approval | PASS: cancel no download, confirmation saves valid PDF, trace exports | screenshots/pdf_approval.png; screenshots/download.png; logs/ui_downloaded_trace.jsonl |
| Metrics | Required selector operation | Select another real benchmark report and verify contents | PASS: s1_dom_approved/report.json displayed | screenshots/metrics.png; logs/targeted_controls_results.json |
| BiLSTM | Required current checkpoint load | No weights/prediction rewriting | PARTIAL: loads consistently; raw slots and long commands remain limited | logs/component_results.json; screenshots/prediction.png |
| YOLO and overlay | Required real detector execution | Preserve real boxes and ambiguity refusal | PARTIAL: fixture PDF succeeds; six-class generalization insufficient | screenshots/yolo_overlay.png; screenshots/yolo_download.png; screenshots/six_class_detector_probe.png |
| Existing voice | Physical input unverified | Exercise existing recorder/transcribe/edit/execute with synthetic WAVs | PARTIAL: seven prerecorded cases pass; physical input NOT TESTED | logs/voice_results.json; screenshots/voice.png |
| Refusal timing | FAIL: hardcoded zero elapsed | Measure preparation time | PASS: nonzero actual time | logs/chrome_final_smoke_results.json |

## Actual tests

- Final full pytest: **131 passed**, zero failures/errors. Terminal: 131 passed, five CPU pin_memory warnings, 48.58s. JUnit duration 48.58s includes its own setup/teardown scope. Evidence: logs/pytest_release.xml.
- Final emergency file: 9 passed in 9.56s. Earlier focused agent/voice/emergency run: 29 passed before the additional Wikipedia regression. Evidence: logs/emergency_latest.xml and logs/focused_final.xml.
- Broad installed Chrome phase: 28 PASS checks, 14/14 supported tasks, 10 expected refusals, zero failed checks. This preceded the final narrow selector/timing/search-field guards.
- Post-guard Chrome smoke: 11 PASS checks, 8/8 supported tasks, one expected refusal. Targeted controls: three PASS checks including live Kaggle navigation and actual metrics selection.
- Extra public Wikipedia document search: initial FAIL (clarification despite highlighted exact match), preserved in logs/public_find_results.json. Corrected run: two PASS checks including startup and the same public command.
- Final-source local Chrome workflow: 6 PASS checks, 5/5 supported tasks, zero retries. Evidence: logs/chrome_release_results.json.
- Existing Streamlit smoke script: 6 checks passed using bundled Chromium, no page errors, zero PDF approvals. Distinct from installed-Chrome testing. Evidence: logs/legacy_ui_smoke.json.
- Voice: 8 prerecorded cases PASS through installed Chrome. Search, Wikipedia, neural-network search and scroll executed; fresh-history back clarified, PDF requested approval then cancelled, unsupported delete rejected. Physical microphone success is not claimed.
- Components: 8 controlled scenarios PASS. Injected timeout/download failures and tied candidate rows are explicitly mocks; denied/missing recorder failures were simulated. Evidence: logs/component_results.json.
- Chrome console errors and failed-request lists are empty in all saved phases. Dependency check: no broken requirements found.

Phases repeat commands; do not sum them into independent model accuracy or original dataset test metrics.

The legacy smoke harness initially picked up another concurrent browser session's result from the shared worker folder. It now filters the expected command and cancels pending PDF before its next instruction. The corrected sequential run passes. No tests were disabled. Windows default pytest temp access failed; the final run used a fresh workspace-local basetemp.

## Working demo

Open http://127.0.0.1:8502 in Windows Chrome. Starting page: http://127.0.0.1:8766/. Use hybrid grounding and Force YOLO off for the main demo. Enable Show browser window to observe the separate automation window; each bounded command closes its browser after capture and replays URL history/viewport for subsequent commands. Persistent login/cookies are not supported.

Preview and Run each instruction separately:

1. Open the website.
2. Search for attention is all you need.
3. Open the first relevant search result
4. Download the PDF.
5. Inspect http://127.0.0.1:8766/sample.pdf and the approved destination; cancel or explicitly Confirm this PDF download.
6. Inspect final status, screenshot, execution events and Download execution trace.
7. Go back.

Other verified commands: Search for graph algorithms.; Find a document about neural networks.; Scroll down 500 pixels.; Scroll up 100 pixels.; Go to Kaggle. Write me a poem. is an expected rejection. Find a document about graph algorithms. succeeds on Wikipedia Special:Search; the unchanged local catalogue has no matching graph document and correctly clarifies.

Changing prepared inputs requires Preview again. Confirm or cancel pending downloads before another command. Approved download root: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads. Metrics come from real report files.

## Model and file integrity

BiLSTM loads on CPU; vocabulary size 379. Saved label maps, finite parameters, tensor compatibility and repeat predictions were checked. Validation threshold remains 0.6505488753318787. This does not prove general language accuracy. The final Attention search raw slot was QUERY=all with an invalid BIO transition; the existing literal-query parser preserved the explicit full query. Raw output remains displayed. The long compound dataset request remains OUT_OF_SCOPE.

YOLO loads on CPU with SEARCH_INPUT, BUTTON, LINK, TAB, MENU, DOWNLOAD_CONTROL. Separate six-control fixture: 3 actual boxes, all BUTTON, at conf=0.25; valid coordinate geometry, insufficient class coverage. Forced fixture PDF used actual YOLO candidates and coordinate clicks with DOM metadata enrichment, not pure pixels-only grounding. No detector was retrained.

Final UI-approved PDF: 473 bytes, 1 readable page, valid PDF, exact SHA-256 match to fixture. File: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads\d76bf058_sample.pdf. Cancellation made no download; explicit confirmation produced zero duplicates. No external PDF was approved during these repairs.

Checkpoint hashes match the baseline:

- artifacts/phase2/bilstm_s2/best.pt: 68ea5901b8ecccd9b3890de9147551267e441a564d4f1ac9db30b526603f1665

- artifacts/phase2/yolo_pre_v1/detector/weights/best.pt: 5995003ad6ae998ed355991c28de6a7887195fa292b8f982ed9c372fa534d117

## Modified files and remaining limits

Implementation: src/neuropilot/agent/planner.py, executor.py, grounding.py, app.py; scripts/run_agent_command.py. QA: tests/test_emergency_repairs.py; scripts/test_neuropilot_chrome.py, smoke_agent_app.py, audit_agent_components.py. Documentation: README.md, this report, INITIAL_DIAGNOSIS.md. Git ignore/attributes retain unique raw run folders locally and preserve original evidence log bytes.

Remaining limits: compound dataset acquisition unsupported; physical microphone NOT TESTED; YOLO six-class generalization and raw slot accuracy PARTIAL; arbitrary layouts and authenticated workflows unverified. Public sites may change/block requests. These results establish the listed functions only. No annotations were marked human-approved; no approval policies or test split assignments changed.

## Exact startup commands

App and fixture are already running. Do not start duplicates. At diagnosis, port 8501 served a separate copied project and was left untouched. The final service snapshot shows no listener on 8501; this repair did not terminate that service. Ports 8502 and 8766 remain listening.

If stopped, use two PowerShell terminals.

Terminal 1:

~~~powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
.\.venv-gpu\Scripts\python.exe scripts/serve_agent_fixture.py --port 8766
~~~

Terminal 2:

~~~powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
.\.venv-gpu\Scripts\python.exe -m streamlit run src/neuropilot/agent/app.py --server.address 127.0.0.1 --server.port 8502 --server.headless true --server.fileWatcherType none --browser.gatherUsageStats false
~~~

Open [NeuroPilot](http://127.0.0.1:8502). Annotation review on 8765 is separate.

Reproduce checks with a new output suffix each run:

~~~powershell
.\.venv-gpu\Scripts\python.exe -m pytest -q --basetemp=artifacts/emergency_pytest/manual_01
.\.venv-gpu\Scripts\python.exe scripts/smoke_agent_app.py --url http://127.0.0.1:8502 --output artifacts/agent/ui_smoke_manual_01
~~~

Evidence: [all results](chrome_results.json), [initial diagnosis](INITIAL_DIAGNOSIS.md), [download](screenshots/download.png), [YOLO overlay](screenshots/yolo_overlay.png), [exported trace](logs/ui_downloaded_trace.jsonl), [hashes](logs/checkpoint_integrity.json).
