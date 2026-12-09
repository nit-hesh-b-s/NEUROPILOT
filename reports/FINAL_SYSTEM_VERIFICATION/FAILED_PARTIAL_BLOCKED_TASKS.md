# Unresolved, partial and blocked cases

Earlier failures are also retained in the complete report and original phase JSON files.
## T13 — Exact PDF batch (PARTIAL)

> Find three publicly available CNN research PDFs, open their abstract pages, and request a single approval for all three downloads with exact URLs, filenames, destination and size limits.

**Expected checks**

- three real URLs and opened abstracts
- one precise batch approval
- approved files pass size, signature/parser validation

**Execution scope:** Recorded real provider response replay through corrected compiler and actual Chrome workers; NOT fresh live interpretation
**Observed counts/status:** {'requested': 3, 'selected': 3, 'verified_results': 3, 'downloaded_verified': 0, 'pending': 3, 'failed_files': 0}
**Duration:** 12.1301514999941 seconds; this is the recorded final attempt/procedure, not a pooled benchmark.
**Evidence:** [acceptance_recorded_replays.json](acceptance_recorded_replays.json)
**Trace:** [a16ef0dffa4a_trace.jsonl](evidence/T13/a16ef0dffa4a_trace.jsonl)

| Actual title | Source / abstract URL | Date | Authors |
|---|---|---|---|
| Comparative Evaluation of CNN, CNN-LSTM, and CNN-AGRU Architectures for Encrypted Network Traffic Classification | https://arxiv.org/abs/2612.00227v1 | 2026-11-30 | Venu Siddapura Govindaraju; Rujjal Sada; Imadaldin Berika |
| Malware Classification using Diluted Convolutional Neural Network with Fast Gradient Sign Method | https://arxiv.org/abs/2601.09933v1 | 2026-01-14 | Ashish Anand; Bhupendra Singh; Sunil Khemka; Bireswar Banerjee; Vishi Singh Bhatia; Piyush Ranjan |
| Simultaneous Estimation of Elliptic Flow Coefficient and Impact Parameter in Heavy-Ion Collisions using CNN | https://arxiv.org/abs/2411.11001v1 | 2024-11-17 | Praveen Murali; Sadhana Dash; Basanta Kumar Nandi |

**Exact file targets / outcomes**

- https://arxiv.org/pdf/2612.00227v1 → C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads\research\357797a9ee05428782fdbeee08da4637\2612.00227v1.pdf; limit 52428800 bytes; approval pending; download pending.
- https://arxiv.org/pdf/2601.09933v1 → C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads\research\357797a9ee05428782fdbeee08da4637\2601.09933v1.pdf; limit 52428800 bytes; approval pending; download pending.
- https://arxiv.org/pdf/2411.11001v1 → C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads\research\357797a9ee05428782fdbeee08da4637\2411.11001v1.pdf; limit 52428800 bytes; approval pending; download pending.

- Final correction exercised using a recorded real provider response, not a fresh live interpretation. Earlier live failures/503 responses remain in attempt history.
- File discovery completed; exact new targets still require explicit authorization/verified transfer. Earlier approvals are not reused.

**Genuine screenshots:** [aef3a46fde31_abstract.png](evidence/T13/aef3a46fde31_abstract.png), [93df687654da_abstract.png](evidence/T13/93df687654da_abstract.png), [79670369c0c2_abstract.png](evidence/T13/79670369c0c2_abstract.png)

**Before/after attempts:**
- acceptance_live_first: BLOCKED; [acceptance_live_first.json](acceptance_live_first.json)
- acceptance_live_final: FAIL; [acceptance_live_final.json](acceptance_live_final.json)
- None: None; [acceptance_recorded_replays.json](acceptance_recorded_replays.json)

**Encountered errors (preserved):**
- — FAILED  Some requested operations remain incomplete; see the recorded issues below.  External LLM API HTTP 503. Check the key, model access or quota; no action executed.
- — FAILED  Some requested operations remain incomplete; see the recorded issues below.  The current executor cannot satisfy: request a single approval for all three downloads with exact URLs, filenames, destination and size limits Diagnostic trace: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\interpretation_failures\20261208T192558_5019c92f\trace.jsonl

Actual interpreted fields, validated plan, record metadata, postconditions, timings and retry fields are stored in the linked machine evidence. Missing fields are not invented.

## T14 — Dataset download (PARTIAL)

> Find a suitable open sentiment classification dataset that offers a verified CSV or Parquet file, show the source and proposed destination, and let me approve that file for download.

**Expected checks**

- actual verified file format
- exact URL and destination tied to decision
- approved bytes checked and report updated

**Execution scope:** Fresh live interpretation through actual Chrome Gradio UI; browser actions only where permitted
**Observed counts/status:** {'requested': 1, 'selected': 1, 'verified_results': 1, 'downloaded_verified': 0, 'pending': 1, 'failed_files': 0}
**Duration:** 25.241629099997226 seconds; this is the recorded final attempt/procedure, not a pooled benchmark.
**Evidence:** [acceptance_live_final.json](acceptance_live_final.json)
**Trace:** [781b41ab7c28_trace.jsonl](evidence/T14/781b41ab7c28_trace.jsonl)

| Actual title | Source / abstract URL | Date | Authors |
|---|---|---|---|
| Sachinkelenjaguri/sentiment_classification | https://huggingface.co/datasets/Sachinkelenjaguri/sentiment_classification | unavailable |  |

**Exact file targets / outcomes**

- https://huggingface.co/datasets/Sachinkelenjaguri/sentiment_classification/resolve/61f32dce6d68ad80a25b40c03bb1efc053baa40a/raw/test.csv?download=true → C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads\discovery\90a918ac1b174adba4cebb939ab681cd\a5d1897748d1_test.csv; limit 52428800 bytes; approval available; download not_downloaded.

- File discovery completed; exact new targets still require explicit authorization/verified transfer. Earlier approvals are not reused.

**Genuine screenshots:** [eb89e0f0be60_acceptance_live_final_T14.png](evidence/T14/eb89e0f0be60_acceptance_live_final_T14.png), [5c52b61dd03c_inspected_1.png](evidence/T14/5c52b61dd03c_inspected_1.png)

**Before/after attempts:**
- acceptance_live_first: FAIL; [acceptance_live_first.json](acceptance_live_first.json)
- acceptance_live_final: PASS; [acceptance_live_final.json](acceptance_live_final.json)

**Encountered errors (preserved):**
- — FAILED  Some requested operations remain incomplete; see the recorded issues below.  The current executor cannot satisfy: show proposed destination Diagnostic trace: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\interpretation_failures\20261208T191344_27ecb461\trace.jsonl

Actual interpreted fields, validated plan, record metadata, postconditions, timings and retry fields are stored in the linked machine evidence. Missing fields are not invented.

## T19 — No-results and shortfall (PARTIAL)

> Find twenty papers that exactly match the phrase quantum kiwi convolutional bioprocessor on an academic source, and include only genuinely relevant matches.

**Expected checks**

- no invented count
- explicit zero/shortfall when applicable
- honest final status

**Execution scope:** Fresh live interpretation through actual Chrome Gradio UI; browser actions only where permitted
**Observed counts/status:** {'requested': 20, 'selected': 0, 'verified_results': 0, 'downloaded_verified': 0, 'pending': 0, 'failed_files': 0}
**Duration:** 20.605202899998403 seconds; this is the recorded final attempt/procedure, not a pooled benchmark.
**Evidence:** [acceptance_live_final.json](acceptance_live_final.json)
**Trace:** [72b71cf81bc0_trace.jsonl](evidence/T19/72b71cf81bc0_trace.jsonl)


- Actual academic search returned zero matches. No paper was invented; requested quantity not fulfilled.

**Genuine screenshots:** [cabd1cd97a32_acceptance_live_final_T19.png](evidence/T19/cabd1cd97a32_acceptance_live_final_T19.png)

**Before/after attempts:**
- acceptance_live_first: FAIL; [acceptance_live_first.json](acceptance_live_first.json)
- acceptance_live_final: PARTIAL; [acceptance_live_final.json](acceptance_live_final.json)

**Encountered errors (preserved):**
- — FAILED  Some requested operations remain incomplete; see the recorded issues below.  The current executor cannot satisfy: include only genuinely relevant matches Diagnostic trace: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\interpretation_failures\20261208T191513_c98e30b7\trace.jsonl
- — PARTIAL_SUCCESS  Some requested operations remain incomplete; see the recorded issues below.  Supported constraint validated against the executor: include only genuinely relevant matches  Supported constraint validated against the executor: Exact phrase retained as one quoted source-search term  Only 0 qualifying papers in the inspected candidate pool; requested 20. No substitutes were invented.  Date filter uses initial submission dates within {'start': None, 'end': '2026-12-09', 'anchored_today': '2026-12-09'}. Selection order: relevance. Relevance is the recorded topic-term match score, not a scientific-quality estimate.

Actual interpreted fields, validated plan, record metadata, postconditions, timings and retry fields are stored in the linked machine evidence. Missing fields are not invented.

## T25 — Failed source fixture (BLOCKED)

> Search an intentionally unavailable local source for three sample documents, preserve the failure reason, and return available partial evidence without pretending success.

**Expected checks**

- bounded retries
- correct BLOCKED/PARTIAL/FAIL according to root cause
- no fabricated docs

**Execution scope:** Local fixture procedure using actual application components; no fresh LLM interpretation
**Observed counts/status:** {'status': None}
**Duration:** 1.6421772000030614 seconds; this is the recorded final attempt/procedure, not a pooled benchmark.
**Evidence:** [acceptance_fixtures.json](acceptance_fixtures.json)
**Trace:** See procedure/subtask traces in the linked JSON evidence.


- Intentional unavailable loopback source; failure handling was verified, but documents were not retrieved.

**Before/after attempts:**

Actual interpreted fields, validated plan, record metadata, postconditions, timings and retry fields are stored in the linked machine evidence. Missing fields are not invented.

## T29 — Voice transcription (BLOCKED)

> Speak or transcribe: Find three recent papers about recurrent neural networks and open the best abstracts.

**Expected checks**

- actual voice-to-text if microphone available; otherwise mark physical mic BLOCKED
- editable transcription
- browser outcome checked

**Execution scope:** Synthetic audio upload/transcription plus fresh live LLM and Chrome supplement; physical microphone not executed
**Observed counts/status:** {'status': None}
**Duration:** None seconds; this is the recorded final attempt/procedure, not a pooled benchmark.
**Evidence:** [acceptance_voice.json](acceptance_voice.json), [acceptance_voice_execution.json](acceptance_voice_execution.json)
**Trace:** See procedure/subtask traces in the linked JSON evidence.


- Physical microphone was explicitly skipped by the user; the exact synthetic transcript and browser supplement are recorded separately.

**Genuine screenshots:** [36d2c4699051_abstract.png](evidence/T29/36d2c4699051_abstract.png), [e359e119285f_abstract.png](evidence/T29/e359e119285f_abstract.png), [06468d36ad82_abstract.png](evidence/T29/06468d36ad82_abstract.png), [789344bfe491_acceptance_voice_execution_T29_synthetic_execution.png](evidence/T29/789344bfe491_acceptance_voice_execution_T29_synthetic_execution.png)

**Before/after attempts:**

Actual interpreted fields, validated plan, record metadata, postconditions, timings and retry fields are stored in the linked machine evidence. Missing fields are not invented.
