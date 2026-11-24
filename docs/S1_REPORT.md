# S1 report — minimal integrated browser agent

**TRAIN/VAL INCLUDE SILVER LABELS**

Implemented and verified on phase2-pragmatic after S0 commit 7d267ea. Existing training completed naturally. S1 inference used CPU and completed checkpoints read-only. Raw files, source revisions, frozen splits and annotation approvals were preserved. No held-out model test evaluation was run.

## Implementation

- nlu.py loads the validation-selected BiLSTM s2 on CPU, returns raw intent/slots/confidence and rejects OUT_OF_SCOPE, below-threshold, empty, punctuation-only or overlength input.
- planner.py validates a closed JSON Schema for OPEN_WEBSITE, SEARCH, FIND_DOCUMENT, DOWNLOAD_FILE, NAVIGATE_BACK and SCROLL, plus arXiv search → top result → PDF. Explicit search syntax preserves the full query when the slot head misses a boundary. Raw predictions remain traced.
- grounding.py uses DOM/accessibility attributes first, ranks text/aria relevance and refuses tied matches. It expands a uniquely identified search UI and requires an actual result region for top-result selection. CPU YOLO fallback draws real boxes/confidences for the six classes. Generic buttons/links alone never authorize downloads.
- executor.py uses isolated Playwright Chromium contexts, checked postconditions and at most two retries per step. It stops on explicit website denial/rate limiting. Unexpected browser downloads are disabled. PDF requests require approval for the exact URL and destination under artifacts/downloads, then file existence, nonempty bytes, PDF header and strict pypdf parsing checks.
- trace.py records actual predictions, plan, grounding, timings, errors, screenshots and results in artifacts/agent_runs/*/trace.jsonl.
- app.py shows intent, slots, confidence, validated plan, live events, grounding method, YOLO overlay or DOM screenshot, final status, downloadable trace and real reports. A small worker process avoids the Windows Streamlit asyncio subprocess limitation. URL history supports back across commands; authenticated browser sessions are not persisted.

## Calibration and provenance

Intent threshold 0.6505488753; 136/168 SILVER validation examples accepted, precision 95.5882%, coverage 80.9524%, target precision 95%. This is in-validation calibration, not an independent generalization result, and does not guarantee slot accuracy.

Trailing known-site scope is normalized for search/find routing. Both original and normalized inputs are traced. No benchmark commands were added to training.

| Checkpoint read on CPU | SHA-256 |
|---|---|
| artifacts\phase2\bilstm_s2\best.pt | 68ea5901b8ecccd9b3890de9147551267e441a564d4f1ac9db30b526603f1665 |
| artifacts\phase2\yolo_pre_v1\detector\weights\best.pt | 5995003ad6ae998ed355991c28de6a7887195fa292b8f982ed9c372fa534d117 |

Selection used validation only, in artifacts/phase2/selection.json. S2 validation intent macro-F1 was 0.9456773848 and entity F1 0.8482490272; pretrained YOLO validation mAP50–95 was 0.4176096886. See S0_REPORT.md for the measured training runs and tier counts.

## Functional browser benchmark

Hand-selected functional demonstrations across local fixtures, live arXiv and Wikipedia, one ambiguous page and two unsupported commands. These are separate from frozen NLP/vision test data and do not establish broad reliability. Models were selected before functional debugging. Earlier failures remain under artifacts/agent_benchmarks.

| Mode | Expected outcomes handled | Supported tasks completed | Steps | Retries | Mean seconds | Total seconds | Intervention rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hybrid, full workload | 15/15 (100.0%) | 12/12 (100.0%) | 15 | 0 | 1.458 | 21.874 | 20.0% |
| DOM only, same workload | 15/15 (100.0%) | 12/12 (100.0%) | 15 | 0 | 1.324 | 19.866 | 20.0% |
| Forced YOLO, local subset | 2/4 (50.0%) | 1/3 (33.3%) | 1 | 0 | 1.770 | 7.081 | 100.0% |

Success includes expected refusal; supported task completion is separate. Intervention rate counts clarification, pending confirmation or actual prior PDF approval. Each full run needed two approved PDFs and one ambiguity clarification (3/15). Runtime clarification alone was 1/15 (6.7%). Timings include browser startup/execution, exclude model initialization and human approval time. Actual user replies authorized only the two exact PDF URLs and the benchmark folder.

Both full modes succeeded through DOM locators, so this workload shows no completion benefit from YOLO fallback. Forced YOLO completed the local PDF task using a real prediction, refused the unclear search input and top result, and correctly refused the ambiguous PDF. Forced mode disables DOM candidate generation; DOM text/aria enrichment and postconditions remain active.

| Full hybrid task | Outcome | Steps | Seconds | Method |
|---|---|---:|---:|---|
| local_open | success | 1 | 0.888 | direct |
| local_search | success | 1 | 0.787 | dom |
| local_find | success | 1 | 0.778 | dom |
| local_top_result | success | 1 | 1.365 | dom |
| local_scroll | success | 1 | 1.046 | direct |
| local_back | success | 1 | 0.730 | direct |
| local_pdf_download | success | 1 | 0.910 | dom |
| ambiguous_pdf | clarification_required | 0 | 0.731 | none |
| arxiv_open | success | 1 | 1.441 | direct |
| arxiv_search | success | 1 | 2.990 | dom |
| arxiv_pdf_workflow | success | 4 | 5.352 | direct,dom,dom,dom |
| wikipedia_open | success | 1 | 1.354 | direct |
| wikipedia_search | success | 1 | 3.497 | dom |
| unsupported_poem | rejected | 0 | 0.002 | none |
| unsupported_delete | rejected | 0 | 0.002 | none |

The live workflow opens the first current result, not necessarily the original paper with that title. It opened https://arxiv.org/abs/2611.21398. The earlier run stopped at an actual PDF confirmation gate (s1_hybrid_verified); the user then approved the exact PDF URL.

## Download and UI verification

- Local fixture http://127.0.0.1:8766/sample.pdf: 473 bytes, 1 page; strict PDF validation passed.
- Live arXiv https://arxiv.org/pdf/2611.21398: 717,062 bytes, 7 pages; strict PDF validation passed.
- Both benchmark downloads stayed in artifacts/downloads/benchmark. Unique saved paths and SHA-256 values are in reports/validation/s1_results.json. Comparison runs reused the same explicit URL/folder permissions.
- Six actual UI smoke checks passed: search, open result, cross-command back, DOM PDF confirmation, forced-YOLO confirmation/overlay, and metrics. No page JavaScript errors occurred; no UI PDF confirmation button was clicked. Evidence: artifacts/agent/ui_smoke_final_verified/report.json and screenshots.
- Development fixes addressed Windows Streamlit subprocess execution, hidden arXiv search, transient null document bodies and URL query spaces. The smoke test synchronizes completed Streamlit rerenders and actual worker results.

## Regression results

Final full pytest: **114 passed, 0 failures, 0 errors**, 35.96 seconds. Five CPU pinned-memory warnings. Agent-only suite: 13 passed. Compilation and pip check passed. XML: reports/validation/s1_final_pytest.xml and s1_agent_pytest.xml.

An intermediate new punctuation-only unit check failed because the tokenizer includes punctuation; the explicit alphanumeric guard was corrected and the final suite rerun. Earlier UI-smoke attempts had synchronization/hidden-input selector failures; the final six-check run passed.

## Launch

Use two PowerShell terminals from the project directory. Both servers are currently running; avoid duplicate listeners. The annotation server on 8765 remains separate.

```powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
.\.venv-gpu\Scripts\python.exe scripts/serve_agent_fixture.py --port 8766
```

```powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
.\.venv-gpu\Scripts\python.exe -m streamlit run src/neuropilot/agent/app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --server.fileWatcherType none --browser.gatherUsageStats false
```

Open http://127.0.0.1:8501 in a normal Windows browser. Start at http://127.0.0.1:8766/ with “Search for graph algorithms”, preview and run. For an overlay, start at http://127.0.0.1:8766/paper.html, enable Force YOLO and enter “Download the PDF”. Inspect the exact URL/destination and confirm separately if desired. App downloads default to artifacts/downloads; benchmark subfolder permission does not automatically confirm UI downloads.

For the live workflow: “Search for attention is all you need on arxiv.org, open the top result, and download the PDF”. Inspect the current result. A different PDF URL requires its own approval.

Reproduce checks with fresh output/temp directories:

```powershell
.\.venv-gpu\Scripts\python.exe scripts/smoke_agent_app.py --output artifacts/agent/ui_smoke_next
.\.venv-gpu\Scripts\python.exe scripts/run_agent_benchmark.py --mode hybrid --output artifacts/agent_benchmarks/next_hybrid
.\.venv-gpu\Scripts\python.exe scripts/run_agent_benchmark.py --mode dom --output artifacts/agent_benchmarks/next_dom
.\.venv-gpu\Scripts\python.exe scripts/run_agent_benchmark.py --dom-disabled --only local_search local_top_result local_pdf_download ambiguous_pdf --output artifacts/agent_benchmarks/next_yolo
.\.venv-gpu\Scripts\python.exe -m pytest -q --basetemp=test-results/s1_next
```

These benchmark commands pause unapproved PDFs. Supply --approve-url URL only after an actual exact URL/folder confirmation, never as blanket approval of future results.

pypdf==5.6.1 was installed only in .venv-gpu. requirements-agent.txt and requirements-agent.lock.txt record the agent environment. Existing venvs were left unchanged; Chromium lives under .tools/browsers.

## Remaining limits and next steps

- Gold command approvals: 0; gold image approvals: 0. The natural_test template is still empty: the user must write about 100 commands, including about 15 out-of-scope commands. No reviewer identity, annotation approval or test metric was invented.
- Finish independent human review and import genuine decisions before gold-only test evaluation. Do not reuse the functional benchmark as the frozen dataset test set.
- YOLO search/link generalization is weak, with overlapping or misclassified boxes. Forced YOLO completed only 1/3 supported local tasks. Retain DOM-first operation and review labels before claiming robust vision automation.
- Website markup, ordering and rate limits can change. Denials stop execution. PDFs are limited to 50 MiB, readable and unencrypted.
- Back history replays public URLs; login/cookie continuity is unsupported. Destructive actions, purchases and arbitrary code are outside this minimal demo.
- No original test data was used for inference/model selection. Gold-only dataset evaluation remains blocked by missing real approvals.
