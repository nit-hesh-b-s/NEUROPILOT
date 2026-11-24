# NEUROPILOT — PHASE 1 FINAL REPORT

Generated 2026-11-12T11:35:22.018496+00:00. Scope: dataset engineering, annotation workflows, validation and handoff only.
No model training, pretrained-weight download, or browser-agent implementation occurred.

## 1. Objective and environment

Prepare reproducible primary intent/BIO and six-class UI detection data for RV College of Engineering's
NeuroPilot project. Existing data and source revisions were retained; no new project was created.
Python: 3.11.9 (tags/v3.11.9:de54cf5, Apr  2 2024, 10:12:12) [MSC v.1938 64 bit (AMD64)]. OS platform: Windows-10-10.0.26200-SP0.
Project root: `C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL`. Virtual environment: `.venv`. Matching Chromium: 148.0.7778.96.
Free disk space at environment inspection: 90,216,681,472 bytes.
The GTX 1650 / 4 GB VRAM constraint is user-provided; no GPU training benchmark was run.
No comprehensive project reports were present. Git has no initial commit; current source files are untracked.

## 2. Workspace inventory and preservation

The new baseline is `C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\data\interim\phase1_baselines\20261112T104304Z\baseline.json`. It records the initial file inventory, hashes, repository state,
and frozen split registry, with reversible source/document backups. Raw and manifest changes:
`[]`. Source audit errors: 0.
Full file counts, bytes, source URLs, SHA-256 results and raw/processed correspondence are in
`reports/validation/phase1_workspace_audit.json`. Runtime caches are explicitly distinguished from data.

Reconciled counters:

- `reports/statistics/capture.json.images`: 390 → 426. Historical main collector counter excludes separately stored held-out/validation extension metadata; current review source merges them.
- `images`: 414 → 426. See documented extension metadata/review exclusions; no frozen record was reassigned.

The historical main-collector counter is not the combined review queue; extension metadata is kept separately.
All original 1,120 command assignments and 414 screenshot assignments remain fixed. The new 12-record
validation-only extension has its own source, metadata, source hash and frozen assignment manifest.

## 3. Sources and acquisition

| Resource | Actual local result | Source/revision | Usage |
|---|---|---|---|
| Custom commands | 1120 source records | AI-authored templates, seed 20261112 | Primary; human approval required |
| Custom screenshots | 426 candidates | Original fixtures plus four public documentation sites | Primary; automatic proposals remain provisional |
| Mind2Web | 1009 tasks / 7775 actions; 8 raw shards | Original `17ece8eb89862368edc0cc806acee6fca5163474`, conversion `9ff9f33b028fc6c4ec1d64678bed7f38b91f9a73` | CC BY 4.0; supplementary metadata only |
| WebUI | 300 selected images / 2,837 proposed mappings; 1 raw shard | `9074021bf56a046dce359daf0e5d5dd85e5a033d` | Custom accepted copyright terms; underlying website rights retained |

Public raw acquisition remains 853,670,311 bytes Mind2Web plus 315,882,468 bytes WebUI: 1,169,552,779 bytes total.
No Mind2Web or WebUI file was re-downloaded. All 1,009 Mind2Web task records were independently re-converted
from pinned raw columns and compared to retained metadata/actions. All 300 WebUI image selections and source
element mappings were checked against their raw row indices and decoded pixels.
See [DATASET_SOURCES.md](DATASET_SOURCES.md) for licences, hashes and restrictions. Mind2Web official evaluation
data was not merged into training. Multi-step tasks were not assigned invented single-intent/BIO annotations.

## 4. Creation, annotation and preprocessing methodology

The command source uses 140 authored template groups, clustered into 136 lexical groups before the original
seeded split. Labels preserve eight slot types, Python Unicode character offsets, exclusive ends, and original
surface spelling. Deterministic word/punctuation tokenization produces BIO labels and reliable token offsets.
Vocabulary fitting uses training tokens only; PAD=0 and UNK=1. Seven intent IDs and 17 BIO IDs are fixed.

Screenshot collection records source URL/family, viewport, actual image dimensions, pixel ratio, scroll state,
timestamp and image hash. DOM/role-derived boxes obey the unchanged six-class precedence rules. Fixture checks
are automatic verification, not human review. Pixel xyxy boxes convert to normalized YOLO center/size values.
Schema-consistent WebUI roles remain distinct from human-validated mappings. No public mapping was merged into gold data.

## 5. Frozen splits and evaluation protocol

NLP provisional splits: `{'test': 168, 'train': 784, 'val': 168}`. Visual candidate splits: `{'train': 372, 'val': 24, 'test': 30}`.
Original shared fixtures remain training-only; Python documentation stays validation; NumPy stays testing;
pandas and Matplotlib remain training candidates. The earlier original QA challenge group stays test-only.

The Python validation pages lacked TAB, MENU and DOWNLOAD_CONTROL proposals. Twelve newly captured views of
an independently authored, validation-only Orchid portal close candidate coverage without inventing those
classes on the Python website. All new labels remain pending. No existing record moved between splits.

| Evaluation cohort | Images |
|---|---:|
| controlled_fixture_training | 360 |
| real_website | 30 |
| heldout_synthetic_test_challenge | 24 |
| independent_synthetic_validation | 12 |

Report metrics separately for controlled training fixtures, synthetic validation, held-out synthetic test
challenges and real websites. The real-site validation/test portions remain small. Synthetic coverage does
not establish broad real-world generalization. There are no model accuracy, F1 or mAP results in Phase 1.

## 6. NLP statistics and QA

Original/current commands: 1120. Recorded approvals: 0; rejections: 0;
pending: 1120. Approved train/val/test: `{'train': 0, 'val': 0, 'test': 0}`.
Average/max length: 8.11 / 22 tokens.
BIO/character errors: 0; exact duplicates: 0; group leakage: `{}`;
cross-split near-template candidates at the documented threshold: 0.
Automated semantic flags: 80, including intentional spelling variants. Flags are
review questions, not confirmed errors or approvals. Corrected examples are unavailable because no reviewer
decisions have been recorded. Original text/labels and correction history are preserved by the importers.

| Intent | Provisional records |
|---|---:|
| OPEN_WEBSITE | 160 |
| SEARCH | 160 |
| FIND_DOCUMENT | 160 |
| DOWNLOAD_FILE | 160 |
| NAVIGATE_BACK | 160 |
| SCROLL | 160 |
| OUT_OF_SCOPE | 160 |

| Slot | Annotated spans |
|---|---:|
| WEBSITE | 115 |
| URL | 72 |
| TARGET | 104 |
| QUERY | 248 |
| FILE_NAME | 136 |
| DESTINATION | 48 |
| DIRECTION | 160 |
| AMOUNT | 96 |

## 7. Visual statistics and QA

Images: 426 across 17 families; 396 synthetic and 30 real-site views.
Recorded approved/rejected/pending images: 0 / 0 / 426.
Proposed boxes: 8434; invalid geometry: 0;
images with empty proposal arrays: 0. Missing-control completeness remains
unverified until human inspection. Exact duplicate groups: 0; near-duplicate
pairs: 299 in 115 connected groups; cross-split near-duplicate pairs: 0.

| Class | Provisional boxes | Approved boxes |
|---|---:|---:|
| SEARCH_INPUT | 228 | 0 |
| BUTTON | 2196 | 0 |
| LINK | 3582 | 0 |
| TAB | 648 | 0 |
| MENU | 216 | 0 |
| DOWNLOAD_CONTROL | 1564 | 0 |

| Candidate split | Class counts in ID order 0 / 1 / 2 / 3 / 4 / 5 | Gold status |
|---|---|---|
| train | 180 / 1998 / 2883 / 540 / 180 / 1516 | 0 approved images |
| val | 24 / 72 / 397 / 36 / 12 / 24 | 0 approved images |
| test | 24 / 126 / 302 / 72 / 24 / 24 | 0 approved images |

| Page family | Screenshots |
|---|---:|
| research_library | 36 |
| documentation_portal | 36 |
| course_catalog | 36 |
| science_journal | 36 |
| public_archive | 36 |
| software_directory | 36 |
| conference_program | 36 |
| knowledge_base | 36 |
| book_collection | 36 |
| technical_reports | 36 |
| python_documentation | 12 |
| numpy_documentation | 6 |
| pandas_documentation | 6 |
| matplotlib_documentation | 6 |
| qa_holdout_archive_workspace | 12 |
| qa_holdout_workshop_planner | 12 |
| phase1_validation_orchid | 12 |

The 360-image development export is retained separately. It is not counted as human-approved training data.
Full overlays and browser editing use original image-space coordinates. Zoom and drawing are covered by
synthetic browser tests. Approval requires inspecting missing controls, role semantics, overlaps and clipped boxes.

## 8. Supplementary WebUI review backlog

Images: 300. Mappings: 2,837. Schema-consistent candidates: 2811; uncertain:
26. Recorded approved mappings: 0. Quarantined elements: 6,572.
Classification: `{'fully_offscreen': 5626, 'partially_clipped': 158, 'ambiguous_role_mapping': 527, 'nonpositive_area': 261}`. Fully offscreen elements are exclusions, not necessarily
annotation defects. Invalid/nonpositive geometry is not repaired into invented labels. Ambiguous roles and
partial boxes remain review items. Missing page identities prevent a trustworthy site-independent WebUI split.
This supplementary backlog does not block primary-dataset readiness independently of primary approvals.

## 9. Review workflow and progress

The existing loopback server is reused at
[http://127.0.0.1:8765/data/interim/annotation_review/index.html](http://127.0.0.1:8765/data/interim/annotation_review/index.html).
The dashboard separates imported approvals, rejected records, pending records, browser-only decisions and
unaccepted editing drafts. It shows approval percentages, boxes, per-split counts and approved class gaps.
No bulk or automatic approval exists. Keyboard navigation never approves a record.

| Priority | Queue | Pending records |
|---|---|---:|
| 1 | NLP test | 168 |
| 2 | NLP validation | 168 |
| 3 | Visual test | 30 |
| 4 | Visual validation | 24 |
| 5 | NLP training | 784 |
| 6 | Visual training | 372 |
| 7 | WebUI supplementary | 300 |

Exact IDs are in `reports/validation/phase1_review_checklist.json`; the GUI exposes matching priority shortcuts.
Use an actual reviewer name and explicit accept/reject. Exported editing drafts are not importable approvals.
Decision imports require matching source fingerprints, preserve the complete decision receipt and original
annotations, and are idempotent. No actual decision files were found in this workspace during this run.
See [QA_REVIEW_WORKFLOW.md](QA_REVIEW_WORKFLOW.md) for the exact import and validation commands.

## 10. Export contract and strict gate

`data/processed/training_ready/approval_manifest.json` is version 2 with dataset
version `phase1-70ec59c22fb5c93d` and export timestamp 2026-11-12T11:26:47.423004+00:00. It records counts,
distributions, provenance, blockers, source fingerprints and exported file hashes. Export state:
`NO_APPROVED_RECORDS`. With no approvals it contains a manifest only, not misleading empty training corpora.
The previous empty provisional approved-export layout was preserved in an archive.

The gate recomputes source integrity and readiness rather than trusting cached READY flags. It checks
review receipts against current annotations, frozen groups, duplicates, BIO/mappings, image bytes/geometry,
all six approved validation/test classes, data.yaml references, exported hashes and matching filenames.
Tampered exports fail without being silently overwritten. No rejected or unreviewed record can enter gold data.

## 11. Actual validation results

Tests passed: 71; failed: 0; skipped: 0.
Dataset validation errors: 0. Evidence: `reports/validation/pytest.xml` and
`reports/validation/datasets.json`. Eight adversarial gate scenarios and expanded real browser interaction
tests use independent synthetic fixtures, not actual dataset approvals. Initial test discovery encountered
10 collection errors because the baseline archive contained duplicate test-module names; `pytest.ini` now
limits discovery to the active tests directory. Every active existing test remains enabled; the initial
failure evidence is retained in `phase1-initial-tests.xml`.

The readiness command was executed and failed as intended while approvals are absent. Its output/exit code
are in `reports/validation/phase1_readiness_gate.json`. This expected gate failure is not a failed pytest test.

## 12. Charts, limitations and Phase 2 handoff

Actual charts: [review progress](../reports/figures/phase1_review_progress.png),
[evaluation cohorts](../reports/figures/phase1_evaluation_cohorts.png),
[intent balance](../reports/figures/commands_per_intent.png),
[class proposals](../reports/figures/boxes_per_class.png), and
[class examples](../reports/figures/visual_class_contact_sheet.jpg).
Semantic correctness, visual completeness and independent human evaluation approvals remain unfinished.
Fixture-heavy data and small real-site holdouts limit generalization claims. No corrected-annotation or
training-performance examples were fabricated. [PHASE2_HANDOFF.md](PHASE2_HANDOFF.md) defines the future
trainer inputs, mappings, padding, masks, cohorts, hardware constraints and validation commands.

**BiLSTM dataset: NOT READY**

**YOLO dataset: NOT READY**

**Phase 1 overall: PARTIAL** — every independent automated step is complete; actual reviewer decisions remain required.
