# NeuroPilot

A local research and browser automation assistant with a React interface, Python
backend, BiLSTM baseline, external LLM planning, DOM/YOLO grounding, Playwright
execution, and explicit approval for exact file downloads.

## Start here

See **[installation and launch instructions](docs/GITHUB_SETUP.md)** for a fresh
Windows checkout, required runtime assets, and supported workflows.

From the existing prepared project folder:

```powershell
npm.cmd --prefix frontend run build
.\.venv-gemini\Scripts\python.exe scripts/start_llm.py --port 7861
```

Enter the API key privately at the hidden prompt, keep the terminal open, and open
**[http://127.0.0.1:7861/](http://127.0.0.1:7861/)**.

Model checkpoints, datasets, credentials, downloaded files and virtual environments
are excluded from this repository. **Restore the runtime assets before running
instructions in a fresh clone**; [the setup guide](docs/GITHUB_SETUP.md) lists their
exact paths and [hashes](docs/RUNTIME_ASSETS.json). The prepared local workspace
already contains them. Model retraining is not part of startup.

Download approval remains explicit. Website availability, authentication, API
quota and supported action constraints can still limit a task. Check the actual
result and trace rather than assuming every operation succeeded.

- [React interface and verification](docs/REACT_FRONTEND.md)
- [Publication-time build and regression checks](docs/GITHUB_PUBLISH_CHECKS.md)
- [Browser verification and limitations](docs/AUTONOMY_VERIFICATION_REPORT.md)
- [Dataset readiness](docs/DATASET_READINESS_REPORT.md)
- [Final IEEE paper (PDF)](reports/IEEE_LaTeX_Final/NeuroPilot_Final_IEEE.pdf)
- [Final IEEE paper (editable Word)](reports/IEEE_WORD_CONVERSION/NeuroPilot_Final_IEEE.docx)

## Earlier workspace and experiment notes

The following retained notes describe previous phases, interfaces and experiments.
Use the launch instructions above for the current React interface.

# NeuroPilot browser agent and dataset workspace

The Gradio browser agent uses Gemini for bounded complex plans, existing BiLSTM inference,
DOM/accessibility grounding, optional CPU YOLO and Playwright Chrome automation. Read-only steps
run after one instruction submission; file downloads require one approval of exact selected targets.

From this existing prepared Windows workspace:

```powershell
.\.venv-gemini\Scripts\python.exe scripts/start_gemini.py --frontend console --port 7861
```

Enter the key at the hidden terminal prompt. Open [NeuroPilot](http://127.0.0.1:7861/?__theme=dark).
Use **Run instruction**, then approve a batch only if files are requested. No Starting URL is required.
Complex interpretation needs a configured Gemini key; simple trained browser commands have an
explicit fallback. See [actual Chrome outcomes and remaining blockers](docs/AUTONOMY_VERIFICATION_REPORT.md).
Live Gemini/Chrome core workflows are verified. Physical microphone testing was skipped by the user; visual-grounding limitations and pending file approvals are documented.
The preserved Streamlit fallback uses `--frontend streamlit --port 8503`.

Dataset preparation and Phase 2 training tools are also retained. Training remains
controlled by the selected label-tier policy: silver train/val is allowed by gold-test; test requires gold.
See [the Phase 2 workflow](docs/PHASE2_TRAINING.md).
Read [the readiness report](docs/DATASET_READINESS_REPORT.md) for actual counts and remaining work.

Python 3.11.9 is available through `.venv\Scripts\python.exe`. Packages are CPU-only dataset tools.
Direct versions are in `requirements-datasets.txt`; exact installed transitive versions are in
`requirements-datasets.lock.txt`. Chromium headless shell is workspace-local in `.tools/browsers`.
Large data, browser binaries, and the environment are excluded from Git. Back up `data/` separately.

On a fresh Windows machine with Python 3.11:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-datasets.lock.txt
$env:PLAYWRIGHT_BROWSERS_PATH="$PWD\.tools\browsers"
.\.venv\Scripts\python.exe -m playwright install chromium --only-shell
```

From this prepared workspace:

```powershell
.\.venv\Scripts\python.exe scripts/init_workspace.py
.\.venv\Scripts\python.exe scripts/inspect_sources.py
.\.venv\Scripts\python.exe scripts/download_mind2web.py --expand
# WebUI terms were explicitly accepted by the user during this acquisition.
# New users must read docs/WEBUI_COPYRIGHT.txt and make their own decision.
.\.venv\Scripts\python.exe scripts/download_webui.py --accept-webui-terms --limit 300
.\.venv\Scripts\python.exe scripts/create_command_dataset.py
.\.venv\Scripts\python.exe scripts/prepare_nlp.py
.\.venv\Scripts\python.exe scripts/inspect_external_sources.py
.\.venv\Scripts\python.exe scripts/collect_screenshots.py --external
.\.venv\Scripts\python.exe scripts/inspect_environment.py
.\.venv\Scripts\python.exe scripts/review_annotations.py
.\.venv\Scripts\python.exe scripts/prepare_yolo.py
.\.venv\Scripts\python.exe -m pytest -q --junitxml reports/validation/pytest.xml
.\.venv\Scripts\python.exe scripts/validate_datasets.py
.\.venv\Scripts\python.exe scripts/generate_dataset_report.py
```

Downloads use pinned revisions from immutable metadata snapshots, a shared configurable 5,000,000,000-byte
transfer budget, SHA-256 manifests, partial files, HTTP validator-based resumption, and a 3 GB disk reserve.
Reruns verify completed files before reuse. To inspect a new upstream version, archive the existing source
snapshots and acquired data rather than replacing revisions in place. Never mix evaluation splits into training.
The initial snapshot strategy is intentionally immutable. A failed or partial transfer is never called complete.

`collect_screenshots.py` resumes from recorded image IDs, preserves existing raw images, and uses local
fixtures plus the explicitly allowlisted public pages. Check their current terms/robots before future collection.
`--limit N` is useful for a smoke capture. `data.yaml` uses the actual absolute workspace path; regenerate it
after moving the project. Empty validation/test directories are intentional until approved labels exist.

See [annotation policy and review commands](docs/ANNOTATION_GUIDE.md),
[public sources](docs/DATASET_SOURCES.md), [Mind2Web conversion](docs/MIND2WEB_PREPROCESSING.md),
and [WebUI conversion](docs/WEBUI_PREPROCESSING.md).

The earlier, overlapping WebUI selection was preserved under `data/interim/webui_selection_v1/`.
The current selection uses one desktop viewport and a perceptual duplicate filter. It contains 300 selected
records, not a guaranteed 300 websites; the released subset omits original page/domain IDs.

Before gold-standard test evaluation: finish primary command and screenshot reviews, including external validation
and the independent NumPy test group. Supplementary WebUI mappings remain a separate review backlog.
Structural validity alone does not establish annotation quality or readiness.

The annotation server uses port **8765**. See [the QA review workflow](docs/QA_REVIEW_WORKFLOW.md) for diagnosis, launch commands, review/export/import steps, and approved-only training gates. The original 390 captures are preserved; 24 original held-out challenge captures bring the current review queue to 414.

Phase 1 completion artifacts: [final report](docs/PHASE1_FINAL_REPORT.md), [Phase 2 data contract](docs/PHASE2_HANDOFF.md), and `reports/validation/phase1_workspace_audit.json`. Current review queue: 426 images after a 12-view validation-only extension; original 414 assignments remain frozen. Fresh reproduction of the local extensions uses `scripts/collect_qa_holdout.py` and `scripts/collect_validation_coverage.py`; they are not required to re-download any public dataset. Approved exports now use version 2 and create a manifest only while approval counts are zero.

S0 experiments: the default gold-test policy permits provisional silver training/validation labels, records their tiers, and blocks test evaluation until all test records are gold. See [the measured S0 report](docs/S0_REPORT.md) for three BiLSTM seeds, the SVM baseline, YOLO initialization comparison, the GPU timebox and the empty natural-test template. No test metrics or human approvals were fabricated.

Minimal integrated agent: see [the measured S1 report](docs/S1_REPORT.md) for benchmarks, CPU provenance, PDF confirmation and limits. Run these in separate terminals from this repository:

```powershell
.\.venv-gpu\Scripts\python.exe scripts/serve_agent_fixture.py --port 8766
.\.venv-gpu\Scripts\python.exe -m streamlit run src/neuropilot/agent/app.py --server.address 127.0.0.1 --server.port 8502 --server.headless true --server.fileWatcherType none --browser.gatherUsageStats false
```

Open http://127.0.0.1:8502. Every PDF requires explicit URL/destination confirmation. The annotation review server remains separate on port 8765.

Voice commands: [recording, local transcription, execution and privacy guide](docs/VOICE_COMMANDS.md). Use the verified working-copy app on port 8502; port 8501 may serve a separate copied project. [Final functional audit](reports/final_chrome_verification/FINAL_FUNCTIONAL_AUDIT.md) records actual Chrome, voice, model and regression evidence.

Emergency repair evidence: [current debug report](reports/emergency_debug/FINAL_DEBUG_REPORT.md) and [raw Chrome results](reports/emergency_debug/chrome_results.json). Use the original workspace at http://127.0.0.1:8502. With starting page http://127.0.0.1:8766/, preview and run each command separately: "Open the website.", "Search for attention is all you need", "Open the first relevant search result", then "Download the PDF." Confirm the displayed local PDF URL and destination to complete the download. The three-dataset Kaggle request is outside the existing prototype; "Go to Kaggle" only navigates to its dataset page. No dataset-download feature or model retraining was added during emergency repairs.

Research collection: [implementation](docs/RESEARCH_WORKFLOW_IMPLEMENTATION.md) and [verified local/live results](reports/research_workflow/FINAL_TEST_REPORT.md). The exact three-paper research instruction now uses a deterministic collection plan, official arXiv metadata, actual Chrome abstract verification, sequential PDF confirmation and CSV export. Existing BiLSTM/YOLO checkpoints are preserved. Recent means an editable calendar-month window, initially 12. Reopen the completed real collection at http://127.0.0.1:8502/?collection=5bbe52b7f186464c844ce1e4243a2e33.


## Model rebuild experiment, 2026-11-26

Actual training/data results: [Rebuild v4 delivery](docs/REBUILD_V4_DELIVERY.md). Reproduction and free-GPU workflow: [commands](docs/REBUILD_V4_COMMANDS.md).

The selected experimental BiLSTM improves the new silver diagnostic but regresses on legacy/safety cohorts; the working app model is preserved. Qwen GPU fine-tuning remains unexecuted, and the new visual proposals are not ready for YOLO training.

## Optional Gemini API interpreter

Select **Gemini API** in the existing app to interpret supported collection goals using Google's API, then preview and run the restricted plan. Source selection, schema validation and exact-file approvals remain separate from model interpretation. This is not BiLSTM/Qwen training. See [local key setup and supported scope](docs/GEMINI_SETUP.md). No key should be pasted into chat or committed.
