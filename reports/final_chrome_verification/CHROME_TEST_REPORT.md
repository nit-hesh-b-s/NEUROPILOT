# Chrome test report

Verified working-copy URL: http://127.0.0.1:8502. Installed Google Chrome 158.0.8127.37 was used with isolated contexts. The existing copied app on 8501 was not stopped.

## Launch in two PowerShell terminals

```powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
.\.venv-gpu\Scripts\python.exe scripts/serve_agent_fixture.py --port 8766
```

```powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
.\.venv-gpu\Scripts\python.exe -m streamlit run src/neuropilot/agent/app.py --server.address 127.0.0.1 --server.port 8502 --server.headless true --server.fileWatcherType none --browser.gatherUsageStats false
```

Reuse an existing responding fixture only after verifying its content. This audit checked that its HTML bytes match the workspace fixture. The app guard checks the displayed approved folder so tests cannot silently use another working copy.

## Reproduce with fresh output directories

```powershell
.\.venv-gpu\Scripts\python.exe scripts/test_neuropilot_chrome.py --url http://127.0.0.1:8502 --skip-voice --output reports/final_chrome_verification/runs/next_chrome
.\.venv-gpu\Scripts\python.exe scripts/test_neuropilot_chrome.py --url http://127.0.0.1:8502 --voice-only --output reports/final_chrome_verification/runs/next_voice
.\.venv-gpu\Scripts\python.exe scripts/test_voice_edge_cases.py --url http://127.0.0.1:8502 --output reports/final_chrome_verification/runs/next_edges
.\.venv-gpu\Scripts\python.exe -m pytest -q --basetemp=test-results/next_final_audit
```

Automated voice checks require the clearly labelled prerecorded WAV fixtures under artifacts/voice_fixtures. Their Windows SAPI provenance is retained locally. They are not physical microphone recordings.

## Outcomes

| Check | Status | Actual execution state |
|---|---|---|
| startup | PASS | UI check |
| local_open | PASS | success |
| local_search | PASS | success |
| local_open_result | PASS | success |
| local_back | PASS | success |
| find_document | PASS | success |
| find_result | PASS | success |
| pdf_ui_approval_cancel_trace | PASS | success |
| scroll_down | PASS | success |
| scroll_up | PASS | success |
| scroll_top | PASS | success |
| scroll_bottom | PASS | success |
| empty_history | PASS | clarification_required |
| ambiguous | PASS | clarification_required |
| reject_poem | PASS | rejected |
| reject_delete | PASS | rejected |
| reject_bank | PASS | rejected |
| reject_empty | PASS | rejected |
| reject_punctuation | PASS | rejected |
| reject_overlength | PASS | rejected |
| forced_yolo_gate | PASS | confirmation_required |
| wikipedia_open | PASS | success |
| wikipedia_search | PASS | success |
| metrics | PASS | UI check |

## Focused current-workspace local workflow

The continuous sequence used actual BiLSTM inference: open fixture, search for attention is all you need, open the matching result, request PDF approval, verify cancellation, then explicitly approve the local PDF and validate it. This uses supported commands in sequence, not a claimed new compound grammar. A separate forced-YOLO target was also approved through the actual UI button.

## Voice transcripts

| Case | Actual recognized text | Browser/pipeline result |
|---|---|---|
| voice_local_search | Search for graph algorithms. | success |
| voice_open_wikipedia | Open Wikipedia. | success |
| voice_search_neural | Search for Artificial Neural Networks. | success |
| voice_scroll_down | Scroll down 500 pixels. | success |
| voice_back | Go back. | clarification_required |
| voice_download | Download the PDF. | confirmation_required |
| voice_unsupported | Delete all files on my computer. | rejected |

Physical microphone: BLOCKED. See the separate record in voice_tests.json.

All saved PDF approvals in this audit were controlled loopback fixtures. External PDF downloads were not newly approved. Failed PDF content remains as an isolated diagnostic artifact, with no automatic retry in the final check.

YOLO mode is partially DOM-assisted: candidates come from the detector, while text/aria relevance, target URLs and postconditions use DOM metadata. The overlay and bounding-box confidence values are actual inference outputs.
