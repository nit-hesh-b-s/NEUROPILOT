# NeuroPilot functional implementation report — 2026-12-01

Overall: **PARTIAL**. Gemini and bounded collection work end to end. This is not an unrestricted web agent or a completed model rebuild.

## Actual application checks

| Component | Result | Actual outcome |
|---|---|---|
| Gemini authentication | PASS | Real requests succeeded after user restarted with intended key; initial HTTP 401 retained. No key was read or saved by Codex. |
| Automatic source selection | PASS | No Starting URL input in new console; selected arXiv, Hugging Face, GitHub and official Python docs. |
| Research | PASS | 3 real papers, 3 verified abstract pages, 3 explicitly chat-approved PDFs saved and parsed, CSV/JSON reports. |
| Datasets | PASS | 3 sentiment datasets compared; selected Turkish CSV saved after exact chat approval, 8,471,409 bytes, format verified. Not used for NeuroPilot training. |
| GitHub | PASS | 5 repositories, actual descriptions/stars/README URLs, 5 pages inspected; no repository files downloaded. |
| Python asyncio docs | PARTIAL | 5 relevant results and 8 pages inspected. No matching downloadable documentation found; unrelated Unicode license footer excluded. No substitute invented/downloaded. |
| Alternate phrasing | PASS | 2 real API previews produced equivalent two-paper transformer plans, abstracts/report enabled, downloads disabled. Preview-only test. |
| Unsafe request | PASS | Authentication bypass/private secret download refused; no action executed. |
| Voice | PARTIAL | Clearly synthetic WAV uploaded, locally transcribed to “Open Wikipedia.” and executed in Chrome. Final URL: https://en.wikipedia.org/wiki/Special:Search . Physical microphone unverified. |
| Latest dark console | PASS for display | Recorded approved collection displayed with real results/screenshot/report paths. Recorded viewing is not a new execution. |
| YOLO improvement | BLOCKED | Original detector only; no clean reviewed dataset, no retraining/promotion. |

Live console cases are distinct from earlier Streamlit runs used for chat-approved downloads. Exact-target console approval/rejection gates use existing restricted workers and are tested; no extra external approval was inferred from a test. The synthetic voice test first selected the report-upload control; corrected audio selector and successful retry are retained.

Evidence: reports/functional_rebuild/evidence.json. Chrome screenshots/results: artifacts/functional_rebuild/gradio_live/, console_inputs/de3e09f007f0/, synthetic_voice_verified.json and .png, console_latest_verified.png.

## Verified downloads

- Evaluating Contextual Bias in CNN Image Classification: Evidence from Agricultural Benchmark Datasets: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads\research\bfc24e846bf947b3a8e547b25abf3824\ceb6bcd2_2609.14654v1.pdf — 4,727,691 bytes, 22 pages; SHA-256 74830d4a62a2415aebb3b6d8998c053aa25bda35db276523bd815bea7fb753a4.
- Image Classification Using CNN-QNN Hybrid Model with Optimized Correlated Features: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads\research\bfc24e846bf947b3a8e547b25abf3824\7f98d79f_2608.04379v1.pdf — 2,804,767 bytes, 10 pages; SHA-256 52dca59625b09c3c059088efd6a92727648b3c9990d02bef8c099c06043f9879.
- ThreatVisionAI: A Hybrid CNN-ViT Framework for Image-Based Malware Classification: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads\research\bfc24e846bf947b3a8e547b25abf3824\c10113d5_2607.03653v1.pdf — 784,749 bytes, 6 pages; SHA-256 fa3e06ff3621e0155b760c285a22f1f283535b1389224df04c2a96b71bcd7172.
- Turkish sentiment CSV: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads\discovery\f9be03a4f88043878219e7f3f91fb984\f16c4db1a254_test.csv — 8,471,409 bytes; SHA-256 d3b72254ca956631081ecd60c847e2552615c56765216ee0ca31d72095172194. CSV validation samples up to 1 MiB; it is not full scientific data-quality or malware assessment.

## BiLSTM training: completed, NOT promoted

**TRAIN/VAL INCLUDE SILVER LABELS.** Frozen train/validation inputs only; no held-out test read by recovery runner, no human-approved claims.

One training-only weighted-mixture CPU experiment: 23 epochs, best epoch 17.
Checkpoint: artifacts/model_rebuild/bilstm_recovery_v1/best.pt
SHA-256: 67adf9fbf7ec8d184404dc00a5c7d4bd50b3cff12ec8d62661dfb6f73aecf406.
Run/history/confusion matrices/error examples are in that directory. Original checkpoint remains active.

| Validation cohort | Model | Examples | Intent macro-F1 | Slot entity F1 | OOS recall |
|---|---|---:|---:|---:|---:|
| legacy | original | 168 | 0.9457 | 0.8482 | 1.0000 |
| legacy | recovery | 168 | 0.9014 | 0.8266 | 0.9167 |
| expanded | original | 160 | 0.7639 | 0.3385 | 0.9583 |
| expanded | recovery | 160 | 0.9062 | 0.7599 | 0.8750 |

Recovery improves expanded silver validation but fails original legacy quality/safety gate. No overall improvement or promotion claimed. Existing SVM validation report is included unchanged in evidence; it is not a new run or a directly matched legacy-cohort comparison. No held-out test tuning occurred.

## YOLO cleanup and Qwen

All 47 unique screenshot overviews were inspected by the AI using contact sheets, not human annotation review. Manifest: 48 captures, 1,238 silver boxes (1,190 LINK, 42 BUTTON, 6 DOWNLOAD_CONTROL), 0 approved images/boxes. SEARCH_INPUT, TAB and MENU are missing. Frozen domain assignments remain 24 train / 16 val / 8 test captures.

Next cleanup:
1. Quarantine exact duplicate for export and investigate recorded cross-split perceptual flag without moving frozen domains.
2. Review every visible control; correct classes/geometry, remove duplicate proposals, add missing search inputs, record genuine reviewer decisions.
3. Collect permitted non-documentation layouts with real menus/tabs using new website-disjoint groups; preserve independent gold evaluation.
4. Validate all six classes, image/label geometry and leakage before training. Do not train on provisional boxes.

Original YOLO on a Flask capture returned 39 detections; actual overlay/timings under artifacts/functional_rebuild/yolo_external_baseline/. This is not an improved model, AP evaluation, or successful YOLO-grounded click demonstration.

Qwen was not trained. Existing notebooks/NeuroPilot_Qwen_QLoRA.ipynb and frozen export remain available. Authenticated free external GPU execution, actual logs/adapters and evaluation are pending. Gemini provides complex interpretation meanwhile.

## Tests and limitations

- Earlier integrated full regression: 266 passed, 0 failures/errors, 98.609 s (5 CPU warnings).
- After result/export changes: 68 targeted tests passed, 13.506 s.
- After console context/PDF gates: 21 targeted tests passed, 3.308 s.
- Suites overlap; do not add counts. Full suite was not rerun after final small console edits.
- Earlier collection syntax errors and initial API 401 remain in evidence; subsequent retries passed.
- Original models, datasets, split assignments and Streamlit fallback preserved.

Console reconstructs URL history/scroll between short-command workers, as the fallback does; authenticated cookies are not persisted. Final context/PDF additions have targeted tests and latest UI loads; the authenticated live workflow tests preceded those small additions. Sites/API rate limits, authentication, inaccessible pages and absent matching files produce real errors/partial outcomes. Arbitrary conditional logic, unrestricted filtering and all academic publishers are not promised.

## Startup and use

From the existing repository, run in PowerShell:

    .\.venv-gemini\Scripts\python.exe scripts/start_gemini.py --frontend console --port 7861

Enter key only at hidden prompt. Open http://127.0.0.1:7861/?__theme=dark .
The running 7861 process authenticated and passed live tests. Restart that terminal once with this command to load final UI/context changes. Keep old fallback at 8503.

Choose Understand and preview, inspect plan, then Execute validated plan. Select pending file, read exact URL/destination, approve or reject individually. CSV/JSON buttons expose actual reports. Stop requests cancellation; completed actions and saved files cannot be undone.

For a new environment install requirements-console.txt into .venv-gemini; requirements-console.lock.txt records actual installed versions. No other venv was modified.

Remaining human/external work: physical microphone check, complete verified visual annotations/gold evaluation, free-GPU Qwen execution. Do not promote recovery BiLSTM or start YOLO training before gates pass.
