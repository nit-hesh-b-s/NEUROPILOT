# NEUROPILOT — PHASE 2 DATA HANDOFF

> S0 update (2026-11-24): the user-authorized default is now gold-test, permitting silver train/val with a mandatory banner and gold-only test evaluation. Current experiments use data/processed/training_tiered/. The strict gold-only workflow below remains available. See [S0_REPORT.md](S0_REPORT.md) for actual runs and validation results.


Phase 2 implementation was requested on 2026-11-18. Training/evaluation code and a separate CPU test
environment now exist; see [the training workflow](PHASE2_TRAINING.md) and
[implementation report](PHASE2_IMPLEMENTATION_REPORT.md). Production training still needs real approvals.
The contracts below remain authoritative. Read current approval
counts, hashes and blockers from `data/processed/training_ready/approval_manifest.json`, and require:

```powershell
.\.venv\Scripts\python.exe scripts/export_approved_datasets.py --require-ready
```

A nonzero exit means stop. Model-specific gates support `--dataset nlp` or `--dataset vision`.
Supplementary WebUI review does not block the primary datasets independently of primary approvals.
No production model has been trained and no pretrained weights have been downloaded. Neural tests use
tiny independent synthetic fixtures, never the workspace's provisional annotations.

## Authoritative approved inputs

| Input | Location |
|---|---|
| Version, source provenance, counts, exported hashes, blockers | `data/processed/training_ready/approval_manifest.json` |
| NLP splits | `data/processed/training_ready/nlp/{train,val,test}.jsonl` |
| Vocabulary | `data/processed/training_ready/nlp/vocabulary.json` |
| Intent mapping and reverse mapping | `data/processed/training_ready/nlp/intent_to_id.json`, `id_to_intent.json` |
| BIO mapping and reverse mapping | `data/processed/training_ready/nlp/slot_to_id.json`, `id_to_slot.json` |
| YOLO configuration | `data/processed/training_ready/vision/data.yaml` |
| Images and normalized labels | `data/processed/training_ready/vision/images/{train,val,test}/`, `labels/{train,val,test}/` |
| Image review lineage | `data/processed/training_ready/vision/provenance.jsonl` |

With no valid approvals the actual directory contains a manifest only. Corpus files are created when
genuine valid approvals exist; the paths above are a contract, not a claim that populated gold splits exist.
The provisional `data/processed/nlp/` files and 360-image `data/processed/vision/` development export retain
unreviewed data and must not be substituted for approved inputs. Regenerate the export after moving the
workspace, since its YOLO path is absolute.

## NLP records, mappings and padding

Each JSONL record preserves `id`, original/corrected `text`, `intent`, character `slots`, immutable
`group_id`/`split`, annotation source, review status and recorded review history. Training fields are:

| Field | Meaning |
|---|---|
| `tokens` | Deterministic word/punctuation token strings |
| `token_offsets` | Python Unicode character `[start,end)` offsets |
| `bio_tags` | O or B-/I- plus a supported slot type |
| `token_ids` | Vocabulary IDs aligned one-for-one with tokens |
| `intent_id` | One integer from the fixed seven-class mapping |
| `slot_ids` | One BIO ID per token, matching `bio_tags` |

Intent ID order is `OPEN_WEBSITE`, `SEARCH`, `FIND_DOCUMENT`, `DOWNLOAD_FILE`, `NAVIGATE_BACK`, `SCROLL`,
`OUT_OF_SCOPE` (0–6). Slot order is `QUERY`, `WEBSITE`, `URL`, `TARGET`, `FILE_NAME`, `DESTINATION`,
`DIRECTION`, `AMOUNT`. BIO IDs are O=0 followed by B-/I- pairs in that slot order, for 17 labels.
Load actual mappings from exported files. The annotation guide remains authoritative for slot semantics.

The vocabulary JSON maps casefolded tokens to unique contiguous integers and is fitted exclusively on
approved training tokens. PAD=0 and UNK=1. Validation/test unknowns use UNK without extending vocabulary.
Use true sequence lengths and padding masks. For a future PyTorch token loss, padded target positions may
use `ignore_index=-100`. Do not ignore label ID 0: it represents the valid O tag. Padding does not add a slot class.

Proposed starter architecture for Phase 2: trainable embeddings of dimension 128; one bidirectional LSTM
layer with hidden size 128 per direction; dropout around 0.2 outside the single-layer recurrent block;
one seven-class intent head and one 17-class token head. Batch size 32 and Adam learning rate 0.001 are
initial settings for later validation, not measured results. Current provisional maximum length is 22
tokens. A documented maximum such as 64 provides headroom; overlength handling must not silently cut slots.
The BiLSTM trainer now implements this contract and refuses production training until its gate passes.

## YOLO contract and hardware

```yaml
names:
  0: SEARCH_INPUT
  1: BUTTON
  2: LINK
  3: TAB
  4: MENU
  5: DOWNLOAD_CONTROL
```

Each PNG has a same-stem label file containing `class_id x_center y_center width height`, normalized by
actual image dimensions. Width/height must be positive; boxes must stay within the image. Empty labels
are permitted only when explicitly accepted by the named image reviewer. Do not infer download intent
from generic link/button appearance. The exported YAML points to actual split directories and fixed class IDs.

The user-provided development constraint is GTX 1650 / 4 GB VRAM. No GPU training benchmark was run.
A small CNN detector such as the documented YOLO11 nano architecture is a candidate for later testing.
Initial hardware-validation settings can use 640-pixel images, batch 2, workers 0 on Windows and seed
20261112. These are starting points, not verified VRAM guarantees. Small UI controls may eventually need
larger images or tiling, selected using validation data. The CPU Phase 2 environment now includes
torch/torchvision and Ultralytics. CUDA installation and real training benchmarks remain pending.

## Frozen splits and evaluation cohorts

NLP candidate assignments remain 784/168/168 with seed 20261112. Rejections may reduce approved counts,
but corrected or rejected validation/test commands must never be moved into training.

Visual candidates are 372 training / 24 validation / 30 test after a documented 12-image validation-only
extension. Every original 414 assignment remains fixed. Original common fixtures stay training-only;
Python documentation stays validation; NumPy documentation stays test; pandas/Matplotlib stay training.
The earlier independent QA challenge templates remain test-only, and the new Orchid template is validation-only.

Report controlled training fixtures, validation-only synthetic pages, held-out synthetic challenges and
real websites separately. The real-site portion has 12 training, 12 Python validation and six NumPy test
views. Synthetic class coverage does not establish generalization to unfamiliar websites. Choose
hyperparameters on approved validation data and evaluate test data after fixing the protocol.

## Supplementary resources and restrictions

Mind2Web retains 1,009 official training tasks and 7,775 ordered actions with original task IDs and
website metadata. Its complex task descriptions are not verified single-intent/BIO data. Keep it separate.
Observe CC BY 4.0 attribution and the publisher's restriction on redistributing unzipped evaluation data.

WebUI remains supplementary. Its custom copyright terms and underlying website rights remain in force.
Schema-consistent role mappings are not human approvals. The subset lacks reliable original page identities,
so arbitrary row splits cannot establish website-independent evaluation. Unreviewed WebUI mappings cannot
enter custom gold data. See `docs/DATASET_SOURCES.md` and the pinned source/legal manifests.

## Revalidate after real review imports

```powershell
.\.venv\Scripts\python.exe scripts/prepare_nlp.py
.\.venv\Scripts\python.exe scripts/prepare_yolo.py
.\.venv\Scripts\python.exe scripts/audit_dataset_quality.py
.\.venv\Scripts\python.exe scripts/export_approved_datasets.py
.\.venv\Scripts\python.exe -m pytest -q --junitxml reports/validation/pytest.xml
.\.venv\Scripts\python.exe scripts/validate_datasets.py
.\.venv\Scripts\python.exe scripts/phase1_workspace_audit.py
.\.venv\Scripts\python.exe scripts/generate_dataset_report.py
.\.venv\Scripts\python.exe scripts/export_approved_datasets.py --require-ready
```

The exact remaining IDs are in `reports/validation/phase1_review_checklist.json`. The local dashboard and
`docs/QA_REVIEW_WORKFLOW.md` describe source-fingerprinted imports, stale-decision rejection, draft recovery
and the distinction between proposals and approvals. The subsequent Phase 2 request authorizes model
implementation; it does not convert pending annotations into approved training data.
