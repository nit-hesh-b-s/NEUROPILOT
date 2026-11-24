# NeuroPilot annotation review and QA

## Open the working local interface

Port 8000 returned HTTP 404 JSON from a `uvicorn` endpoint, rather than the review HTML.
No process on that port was stopped or reconfigured. The generator writes files; it does not start a
persistent server. A dedicated loopback-only server now serves from the absolute project directory,
independent of the terminal working directory. Its default port is 8765; start it below if needed.

Paste this into the address bar of your normal Windows Chrome/Edge browser:

```text
http://127.0.0.1:8765/data/interim/annotation_review/index.html
```

To launch it again, run in PowerShell and keep that terminal open:

```powershell
Set-Location -LiteralPath 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
.\.venv\Scripts\python.exe scripts/review_annotations.py
.\.venv\Scripts\python.exe scripts/serve_review.py --port 8765
```

If the server is already running, reuse it. If a different process occupies 8765, choose another
`--port` and use that port in the URL. The server refuses occupied ports; it never kills their owners.
`http://127.0.0.1:8765/health` identifies the NeuroPilot service and project root.

The server provides static review assets and images. It has no write API. Accepting a record creates an
explicit named browser draft; exporting and importing that file is what records the decision in the dataset.

## Complete human reviews

1. Enter your actual reviewer name. Keep using the same browser profile and port for draft recovery.
2. Start with **Commands**, then **Test**, followed by **Validation**: 168 records each. Check intent,
   text, slot type, boundaries, contextual meaning, and template repetition. Command text selection plus
   “Add selected text as slot” uses Unicode character offsets compatible with Python. Changing text requires
   checking all spans. Automated flags are suggestions, not corrections or approvals.
3. In **Screenshots**, review all controls, including missing objects. All six class IDs appear in the
   legend. Click a box to select it, edit coordinates/class, remove incorrect boxes, or draw missing boxes.
   Editable JSON supports detailed corrections; redraw after editing it. Split/family filters isolate
   Python validation, NumPy testing, and the new held-out challenge templates.
4. In **WebUI**, inspect source-derived proposals and quarantine summaries. “Schema-consistent” means
   a mapping agrees with source roles/geometry; it does not prove image alignment or correct action semantics.
   Generic buttons and links are not automatically download controls. These records remain supplementary.
5. Explicitly accept/save or reject each record, with a note when useful. Export each dataset's decisions
   regularly. Browser drafts survive reloads when local storage is available; exported JSON is the portable backup.
   Restoring JSON into the browser does not alter project files. No review is inferred from viewing or validation.

Apply your actual exported files, adjusting the paths:

```powershell
.\.venv\Scripts\python.exe scripts/review_commands.py --decisions "$env:USERPROFILE\Downloads\command-review-decisions.json"
.\.venv\Scripts\python.exe scripts/review_annotations.py --decisions "$env:USERPROFILE\Downloads\visual-review-decisions.json"
.\.venv\Scripts\python.exe scripts/review_webui.py --decisions "$env:USERPROFILE\Downloads\webui-review-decisions.json"
```

Each importer validates the decision, preserves history and original annotations, and checks fingerprints
to reject stale source versions. Re-importing the same decision is idempotent. Rejection can preserve bad
geometry/spans without forcing you to repair a record you are excluding. Intent, slot, and box corrections
are validated before acceptance. Existing split/group membership is immutable during review.

After applying corrections:

```powershell
.\.venv\Scripts\python.exe scripts/prepare_nlp.py
.\.venv\Scripts\python.exe scripts/prepare_yolo.py
.\.venv\Scripts\python.exe scripts/audit_dataset_quality.py
.\.venv\Scripts\python.exe scripts/export_approved_datasets.py
.\.venv\Scripts\python.exe scripts/review_annotations.py
.\.venv\Scripts\python.exe -m pytest -q --junitxml reports/validation/pytest.xml
.\.venv\Scripts\python.exe scripts/validate_datasets.py
.\.venv\Scripts\python.exe scripts/generate_dataset_report.py
```

`prepare_yolo.py` retains the earlier development export policy. For actual approved training inputs use
**`data/processed/training_ready/`**, which excludes every unreviewed fixture label and every WebUI mapping.
Its `approval_manifest.json` records approved counts and readiness. Changed exports are archived, not deleted.
No existing raw file is overwritten. Reviewed NLP corrections retain the original 784/168/168 assignments;
rejecting examples can reduce counts but cannot move other records between splits.

## Automated QA evidence

`reports/validation/qa_audit.json` records exhaustive automated checks of 1,120 commands, 426 images
(390 original, 24 test challenges and 12 validation-only views), and all 2,837 WebUI mappings. It includes heuristic findings,
quarantine categories, split/class coverage, and baseline hashes. Original raw data, manifests, frozen
commands, WebUI annotations, and the original screenshot proposal file are unchanged.

The 24 added images use two original held-out page families under `fixtures/qa_holdout/` and one shared
test-only group. Their labels remain provisional. Their separate metadata file is
`data/raw/custom_screenshots/qa_holdout_metadata.jsonl`; the original 390-record proposal file stays intact.
They add missing test class coverage. Real-site evaluation remains limited to the small NumPy group,
and the Python documentation portion lacks TAB/MENU/DOWNLOAD_CONTROL proposals. The 12 separate Orchid
validation views provide provisional coverage for those classes; they do not establish real-site coverage.

Full previews with all six class legends are under `data/interim/annotation_review/qa_previews/` and
`webui_qa_previews/`. Valid geometry does not prove all controls were found. Human completeness inspection
is still necessary. Independent synthetic browser tests verify accept/edit/reject/export without applying
test decisions to real records.

## After approval, before training

This command is a readiness gate and exporter; it does **not** train a model:

```powershell
.\.venv\Scripts\python.exe scripts/export_approved_datasets.py --require-ready
```

It currently exits NOT READY because there are no recorded human approvals. Review completeness,
nonempty approved splits, all seven training intents, and all six detector classes in train/val/test are required.
The approved language input files will be `data/processed/training_ready/nlp/{train,val,test}.jsonl`.
BiLSTM and YOLO training/evaluation entry points are now implemented. Their independent synthetic tests
passed; production training remains blocked by this approval gate.

After the appropriate model's gate passes, use the installed CPU training environment and guarded entry points:

```powershell
.\.venv-training\Scripts\python.exe scripts/train_bilstm.py --check
.\.venv-training\Scripts\python.exe scripts/train_yolo.py --check
.\.venv-training\Scripts\python.exe scripts/train_bilstm.py --output artifacts/phase2/bilstm_v1
.\.venv-training\Scripts\python.exe scripts/train_yolo.py --output artifacts/phase2/yolo_v1
```

Every training invocation rechecks approvals before loading a model. Default YOLO initialization uses
the packaged architecture without pretrained weights. GPU use and VRAM requirements remain untested.
Use a new run directory for each experiment. See [Phase 2 training](PHASE2_TRAINING.md) for configurations,
checkpoint selection, separate test evaluation and the actual CPU dependency versions.

## Current Phase 1 completion workflow

The original 414 records remain intact. Twelve independent validation-only Orchid views bring the combined image queue to 426 (372 train / 24 validation / 30 test). These close proposal coverage for missing validation classes without assigning those classes to the Python documentation pages. All labels remain pending. See `reports/validation/phase1_review_checklist.json` for the exact ordered record IDs.

The dashboard counts imported, fingerprint-verified approvals separately from browser decisions and unaccepted editing drafts. Use Save unaccepted editing draft to pause work; Download editing drafts backs those up without approval. Restoring a conflicting local correction requires confirmation. Imported decisions are reconciled with browser copies while the full server-side review history is retained. Zoom changes display scale only; exports retain original image coordinates.

Review imports now require source fingerprints. Export version 2 also verifies current annotations against their review receipts, frozen groups, source geometry, vocabulary/mappings, all six approved classes in each image split, YAML paths and exported-file hashes. Cached READY flags cannot override source evidence. With no approvals, `training_ready/` contains only its truthful refusal manifest; empty training corpora are not created. All previous exports are preserved in archives. The gate failing because of pending real reviews is expected.

After review imports, run `scripts/phase1_workspace_audit.py` as well as the existing validation pipeline. `scripts/generate_dataset_report.py` refreshes `PHASE1_FINAL_REPORT.md` and the readiness summary using actual audit/test outputs. The Phase 2 data contract is in `PHASE2_HANDOFF.md`; implemented training and evaluation are documented separately in `PHASE2_TRAINING.md`. Review actions alone never start training.
