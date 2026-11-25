# Research collection: final implementation report

25 November 2026. Branch phase2-pragmatic. Recovery tag: research-workflow-baseline-20261125.

**One real collection completed: SUCCESS.** The exact user instruction selected three official arXiv records, opened and verified all three abstracts in installed Chrome, and downloaded and validated all three PDFs after the user explicitly approved their exact URLs and folder in chat. The final UI table and CSV were reopened and verified in a fresh isolated Chrome context.

[Open this completed collection](http://127.0.0.1:8502/?collection=5bbe52b7f186464c844ce1e4243a2e33) · [actual CSV](sample_output/live_collection.csv) · [JSON](sample_output/live_collection.json) · [Chrome evidence](chrome_results.json)

| Component | Status | Actual evidence |
|---|---|---|
| Deterministic goal parser and bounded plan | PASS | Topic CNN-based image classification; count 3; recent/newest; abstracts/PDF/list requested |
| Official arXiv metadata | PASS | 30 API records retrieved; 3 qualified/selected; no fictional substitutions |
| Dates and relevance | PASS | Displayed window 2025-11-25 through 2026-11-25; keyword groups match title/abstract; initial submission dates checked |
| Streamlit results | PASS | Titles, authors, dates, abstracts, links, status, progress, raw model outputs and exports |
| Abstract browser verification | PASS | 3 actual Chrome navigations; expected URL/ID/title and readable abstract matched |
| Local UI approval/download | PASS | 3 labelled-fictional PDFs explicitly confirmed through actual UI; signature/parser checked; correct CSV |
| Live approval/download | PASS | 3 exact URLs/folder approved by user in chat; sequential worker saved and verified 3 real PDFs |
| CSV and saved result | PASS | 3 real rows; actual saved paths; UI CSV equals disk CSV byte-for-byte |
| Rerender/duplicate protection | PASS | Completed view rerender created no worker or PDF; duplicate approval refused in tests |
| Existing simple commands | PASS | Actual Chrome scroll command; targeted old-agent/voice regressions |
| Physical microphone research workflow | PARTIAL | Existing voice interface and shared goal routing preserved; no new physical microphone end-to-end check |
| Checkpoints/data policy | PASS | Both checkpoint hashes unchanged; no retraining, new training datasets, approval-record or split edits |

The local fixture is explicitly fictional. Its PDFs are generated test files and are not presented as arXiv papers. Initial live metadata retrieval was uncached; the successful browser rerun reused that official response from the short-lived cache. Live PDF confirmations were **chat approvals**, not fabricated UI clicks; the local workflow exercised all three actual UI confirmation buttons.

## Real downloaded papers

| arXiv ID | Title | Initial submission | PDF verification |
|---|---|---|---|
| [2611.29944v1](https://arxiv.org/abs/2611.29944v1) | KGLP-Net: Kalman-Reliable Global--Local Learning With Group Fisher Pruning for Hyperspectral Image Classification | 2026-11-23 | 5808459 bytes; 16 pages; valid PDF |
| [2611.30593v1](https://arxiv.org/abs/2611.30593v1) | Advancements in Diabetic Retinopathy Classification Using Novel Multi-Stacked U-Net Architectures | 2026-11-23 | 2138940 bytes; 23 pages; valid PDF |
| [2611.29993v2](https://arxiv.org/abs/2611.29993v2) | One Size Doesn't Fit All: Input Adaptive Class Activation Mapping for Improved Visual Explanations | 2026-11-23 | 14468097 bytes; 19 pages; valid PDF |

The actual filenames, complete author lists, URLs and paths are in the linked CSV/JSON. Files remain inside the explicitly approved artifacts/downloads/research/5bbe52b7f186464c844ce1e4243a2e33 directory. The PDFs are not added to Git.

## Targeted tests and fixes

- 57 targeted tests passed in 22.04s: parser, source, UI, real-model/browser integration and existing agent/voice/emergency regressions. The full pytest suite and large benchmarks were not run.
- After adding truthful approval provenance: 6 focused integration tests passed in 10.43s.
- Final UI changes: 2 tests passed in 4.53s.
- Installed Chrome 158.0.8127.37: 10 local workflow checks passed, live search/three abstract verifications/CSV passed, then completed-live-view check passed. These repeated phases are not independent model accuracy metrics.
- Actual defects reproduced and fixed: unsupported nested Streamlit expanders; arXiv category h1 before the paper title. Before/after JUnit and Chrome failures are preserved under logs/. Initial test-harness dropdown/status-text locator mistakes were corrected; tests were not disabled.
- Final app log has no runtime exception; app and fixture health endpoints return HTTP 200.

The BiLSTM still predicts its trained seven intents. A deterministic router handles the recognized multi-step goal separately. Raw predictions, including original single-intent misclassification and per-action model output, are retained. arXiv supplies metadata; Playwright performs actual browser navigation. Direct metadata URLs do not require YOLO, and no YOLO detections are invented. DOM/YOLO grounding for existing simple actions is preserved. Models/calibration remain provisional-silver experiments; this is functional verification, not independent gold model evaluation.

## Use and launch

The application is already running. Paste the exact instruction into Instruction, keep Research metadata source = arXiv (live), set Recent window if desired, click Preview prediction and plan, then Run research collection. Confirm or cancel each exact PDF individually. Voice-transcribed instructions enter the same parser after Execute Voice Command, then expose the same research Run/approval controls.

For a repeatable local demo, choose Local research fixture (fictional test data). To inspect the completed real run without downloading again, use the completed-collection link above.

If stopped, run from the repository in separate PowerShell terminals:

~~~powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
.\.venv-gpu\Scripts\python.exe scripts/serve_agent_fixture.py --port 8766
~~~

~~~powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
.\.venv-gpu\Scripts\python.exe -m streamlit run src/neuropilot/agent/app.py --server.address 127.0.0.1 --server.port 8502 --server.headless true --server.fileWatcherType none --browser.gatherUsageStats false
~~~

Limits: 1–5 papers, explicit supported English patterns, arXiv only, a 30-record candidate pool, transparent keyword relevance rather than semantic ranking, possible source/navigation failures. Recent means configurable calendar months anchored at preview, initially 12. The workflow is domain-specific, not arbitrary autonomous reasoning. Failed or missing PDFs are reported; no documents are invented to fill a shortfall.

[Implementation details](../../docs/RESEARCH_WORKFLOW_IMPLEMENTATION.md) · [live execution trace](logs/live_execution_trace.jsonl) · [model hashes](logs/model_integrity.json) · [completed table screenshot](screenshots/live_completed_table.png)
