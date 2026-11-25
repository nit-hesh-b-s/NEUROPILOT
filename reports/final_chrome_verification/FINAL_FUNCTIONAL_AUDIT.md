# Final functional audit - 2026-11-25

**TRAIN/VAL INCLUDE SILVER LABELS**

This audit continues phase2-pragmatic. Existing BiLSTM and YOLO checkpoints are unchanged, as verified by SHA-256. No datasets were acquired or modified, no models were retrained, and no annotation approvals or gold test scores were invented.

## Actual results

- Full Chrome suite: 24 checks passed; 13/13 supported tasks completed, 8 expected refusal cases, 0 unexpected failures.
- Mean supported-task execution: 2.244 seconds; retries 0; 4 cases needed approval/clarification. Grounding events: DOM 7, YOLO 1. Expected refusals and pending confirmation are reported separately from task completion.
- Focused post-fix local demo: 4/4 supported tasks completed; the forced-YOLO local PDF was also actually approved and validated. Both UI approvals were controlled local tests, not annotation reviews.
- Final regression suite: 122 passed, zero failures/errors, 47.16 seconds. Five CPU pinned-memory warnings. pip check passed.
- Prerecorded voice: 7/7 cases handled; 4 completed browser commands, 2 expected refusals and 1 PDF waiting for confirmation.
- Four correct-workspace recorder edge checks passed: playback, silence rejection, actual Chrome microphone denial and explicitly simulated missing device.
- Physical microphone status: BLOCKED. It is not inferred from synthetic speech.

## Function status

| Function | Implemented | Chrome tested | Passed | Evidence | Issues |
|---|---|---|---|---|---|
| App startup, text controls, correct workspace | Yes | Yes | PASS | Current local demo, startup | Port 8502; 8501 now belongs to a separate copied project |
| Installed Google Chrome and isolated profiles | Yes | Yes | PASS | chrome_test_results.json | Chrome 158.0.8127.37; no normal profile accessed |
| OPEN_WEBSITE, local and Wikipedia | Yes | Yes | PASS | local_open / wikipedia_open | Public-site behavior can change |
| SEARCH, local and Wikipedia | Yes | Yes | PASS | local_search / wikipedia_search | Actual query URL and state checked |
| FIND_DOCUMENT and result navigation | Yes | Yes | PASS | find_document / find_result | No find-only download |
| PDF confirmation, cancel, valid saved file | Yes | Yes | PASS | pdf_ui_approval_cancel_trace | Actual Streamlit buttons; loopback test only |
| NAVIGATE_BACK and empty history | Yes | Yes | PASS | local_back / empty_history | Fresh Chrome about:blank is not treated as public history |
| Scroll down 500, up, top, bottom | Yes | Yes | PASS | scroll_* logs | Observed Y: 0->500; 1589->939; 1589->0; 0->1589 |
| Unsafe, unsupported, empty, punctuation, long input | Yes | Yes | PASS | reject_* | Refusal trace; no browser action |
| BiLSTM CPU load, maps, finite tensors, consistency | Yes | Chrome + direct | PASS | component_results.json | Actual fixed checkpoint; no training |
| BIO decoding and slot semantics | Yes | Yes | PARTIAL | Raw predictions and nlu probe | Some wrong boundaries; deterministic literal parsing is separate |
| Restricted planner and valid schema | Yes | Valid UI + unit | PASS | Plans and pytest.xml | Unknown-action/parameter rejection tested in unit suite |
| Local multi-step workflow through application | Yes, sequence | Yes | PASS | postfix_local_demo | Supported commands in sequence; no invented long-command capability |
| Live arXiv compound download | Yes | No new run | NOT TESTED | Historical S1 only | No external PDF was newly auto-approved |
| DOM roles, text, aria, visible/enabled controls | Yes | Yes | PASS | Full suite + controlled components | Evidence on selected fixtures/sites, not universal robustness |
| DOM ambiguity and missing result refusal | Yes | Yes | PASS | ambiguous / component checks | Ambiguous DOM matches refuse rather than arbitrary fallback clicks |
| YOLO CPU, six configured classes, box geometry/timing | Yes | Chrome screenshots | PASS | component_results.json | Actual model outputs and pixel coordinates |
| Detection quality across all six classes | Partial | Yes | PARTIAL | six-class fixture overlay | Only 3 BUTTON detections at 0.25 on this page |
| Overlay rendering and viewport scaling | Yes | Yes | PASS | yolo_overlay / screenshot manifest | Actual images, not generated artwork |
| Forced YOLO target and approved local download | Yes | Yes | PASS | Current local demo forced_yolo_gate | YOLO candidates with DOM text/aria enrichment; not visual-only |
| Missing DOM triggers actual YOLO fallback | Yes | Controlled Chrome | PASS | component missing_controls | No confident safe target leads to clarification |
| Overlapping tied visual candidates | Safe refusal | Mock candidates | PARTIAL | component_results.json | Explicit mocked candidates, not claimed real detector output |
| Misclassified candidate robustness | Partial | Selected cases | PARTIAL | YOLO overlays and semantic guards | No broad accuracy claim or all-class success |
| Low-confidence filtering | Yes | Screenshot inference | PASS | 0.25 and 0.99 model checks | No arbitrary click on empty/conflicting candidates |
| Retry limit and navigation timeout | Yes | Injected failure + Chrome | PASS | component_results.json | Timeout operation is explicitly mocked; two retries maximum |
| Invalid PDF and no repeated failed download | Yes | Yes | PASS | component_results.json + new regression cases | One invalid local file/request; zero automatic retries |
| Delayed controls | Partial | Controlled page | PARTIAL | component_results.json | Explicit readiness wait demonstrated, not general dynamic-page recovery |
| Trace view and actual trace download | Yes | Yes | PASS | ui_downloaded_trace.jsonl | Real JSONL records and source file path |
| Metrics tab reads actual artifacts | Yes | Yes | PASS | metrics case | Provisional-label validation; not gold test scores |
| Native voice recording and playback | Yes | Yes | PASS | voice_tests.json | Synthetic prerecorded capture and browser playback checked |
| Local CPU INT8 ASR and editable transcript | Yes | Yes | PASS | Seven recorded command cases | tiny.en; no cloud speech API |
| Explicit shared voice execution and duplicate guard | Yes | Yes | PASS | voice_to_pipeline cases | Four completions, two expected refusals, one pending PDF |
| Pending PDF survives rerender and voice clear | Yes | Yes | PASS | PDF control case | New commands blocked until approval/cancel |
| Silence and denied microphone permission | Yes | Yes | PASS | recorder_edge_cases | Actual Chrome denial and silent waveform |
| Missing microphone handling | Yes | Simulated | PARTIAL | recorder_edge_cases | NotFoundError injected; hardware was not unplugged |
| Empty/malformed audio, ASR unavailable | Yes | Unit only | PARTIAL | pytest.xml | No live package-removal or broken-model experiment |
| Physical microphone with user speech | Yes | User-operated | BLOCKED | physical_microphone record | No completed physical-microphone execution observed within the manual window |
| Session/cookie continuity | No | No | NOT TESTED | Documented limitation | Fresh isolated contexts and public URL replay |
| Gold-labelled model test evaluation | Outside scope | No | NOT TESTED | Existing gates unchanged | Functional demonstrations are not dataset evaluation |
| Annotation interface on 8765 | Separate service | No | NOT TESTED | Startup inspection | Not needed for this app; no review decisions changed |

## Repairs and preserved limitations

- Shared typed/voice command path; lazy cached local speech recognition, editable transcripts, one-shot submission guards, preserved PDF confirmation, explicit Cancel and visible raw predictions/trace.
- Fixed literal find-query truncation and spoken scroll quantities without changing neural predictions. Raw slot errors remain visible. Fixture query state now replays correctly when a fresh browser opens its result URL.
- Fixed empty Chrome history being mistaken for a previous public page. Fixed the terminal download error branch so it breaks after one consequential request. A failing invalid-PDF experiment exposed three requests despite zero reported retries; final controlled checks and two regression cases now verify one download attempt and two retries only for repeatable actions.
- Earlier concurrent audit attempts used shared worker directories and were discarded for aggregate claims. Actual input-source metadata and request matching were added. Their evidence remains in the unique run directory.
- During continuation, port 8501 had been replaced by a server in C:/Users/nithe/ANN-NEUROPILOT-ZIP/NEUROPILOT-ANNDL. Its process was left untouched. This working copy was launched explicitly at 8502 and verified against its displayed destination and worker paths. The obsolete mismatched helpers were stopped; failed observations were preserved.
- The six-class screenshot produced only BUTTON predictions at the configured threshold. Forced PDF success does not establish general visual reliability. DOM-first operation remains the default; forced mode still uses DOM metadata for relevance and safety.
- No console errors or failed requests occurred in the full Chrome suite. The prerecorded voice suite recorded WAV media ERR_ABORTED entries; these are preserved in logs and do not override verified recording/transcription/execution results. Browser playback was separately verified.

## Checkpoint integrity

| Checkpoint | SHA-256 |
|---|---|
| artifacts/phase2/bilstm_s2/best.pt | 68ea5901b8ecccd9b3890de9147551267e441a564d4f1ac9db30b526603f1665 |
| artifacts/phase2/yolo_pre_v1/detector/weights/best.pt | 5995003ad6ae998ed355991c28de6a7887195fa292b8f982ed9c372fa534d117 |

## Evidence and reproduction

- chrome_test_results.json: full results plus focused current-workspace demo; voice_tests.json: synthetic, physical and edge-case evidence kept separate.
- logs/: regression XML, model provenance, component results, checkpoint integrity, actual downloaded trace, console/network details and screenshot source hashes.
- screenshots/: real Chrome captures of app, raw prediction, plan, search, overlay, approval, saved PDF, trace, rejection and voice input. No screenshot was synthesized.
- Original run directory: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\reports\final_chrome_verification\runs\20261124T180713Z. Previous failed and successful attempts remain intact.

Use the exact launch and test commands in CHROME_TEST_REPORT.md and docs/VOICE_COMMANDS.md. Public markup can change; no access control or rate limit was bypassed.

A controlled submission demo is operational. Remaining limits include imperfect slots/detector generalization, explicitly marked partial fault coverage, fresh browser sessions and unperformed gold dataset evaluation.
