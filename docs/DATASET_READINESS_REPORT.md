# NEUROPILOT DATASET READINESS REPORT

> S0 update (2026-11-24): the user-authorized default is now gold-test, permitting silver train/val with a mandatory banner and gold-only test evaluation. Current experiments use data/processed/training_tiered/. The strict gold-only workflow below remains available. See [S0_REPORT.md](S0_REPORT.md) for actual runs and validation results.


Phase 1 statistics recorded 2026-11-12T11:35:22.018496+00:00; revalidated 2026-11-18.
Phase 1 overall: **PARTIAL**. No production training or pretrained-weight download.
Phase 2 training/evaluation code is implemented; see [its verified report](PHASE2_IMPLEMENTATION_REPORT.md).

| Dataset | Actual current records | Recorded approvals | Approved train / val / test | Status |
|---|---|---:|---|---|
| Custom NLP | 1120 commands | 0 | {'train': 0, 'val': 0, 'test': 0} | PARTIAL |
| Custom vision | 426 images / 8434 proposals | 0 images / 0 boxes | {'train': 0, 'val': 0, 'test': 0} | PARTIAL |
| Mind2Web | 1009 tasks / 7775 actions / 8 verified shards | Supplementary metadata | Official train retained | COMPLETE for selected metadata |
| WebUI | 300 images / 2,837 proposed mappings / 6,572 exclusions | 0 mappings | Not merged into gold | PARTIAL, supplementary backlog |

NLP provisional splits remain 784/168/168. Visual candidates are 372/24/30 after a documented 12-image
validation-only extension; all original 414 assignments remain unchanged. Candidates now cover all six
classes in each split. These are not approved ground-truth counts. Schema-consistent mappings do not equal approval.

Latest full suite including Phase 2: **90 passed / 0 failed / 0 errors / 0 skipped** (2026-11-18).
The earlier Phase 1 suite had 71 passing tests. Neural checks use independent synthetic fixtures only.
Dataset validation errors: **0**. No exact/group leakage or cross-split near-duplicate
images were detected at the recorded thresholds. The 80 semantic command flags and all visual completeness
questions remain review work. Missing approvals produce a truthful manifest-only export and a failing gate.

Review URL: [http://127.0.0.1:8765/data/interim/annotation_review/index.html](http://127.0.0.1:8765/data/interim/annotation_review/index.html).
Follow [the exact prioritized workflow](QA_REVIEW_WORKFLOW.md) and `reports/validation/phase1_review_checklist.json`.
No actual reviewer decision files were found, so no approvals or corrections were invented.

See [PHASE1_FINAL_REPORT.md](PHASE1_FINAL_REPORT.md) for the full source audit, actual distributions,
resolved discovery issue, licences, evidence, validation extension and remaining limitations.
See [PHASE2_HANDOFF.md](PHASE2_HANDOFF.md) for approved input paths and trainer contracts.

Final gate: `python scripts/export_approved_datasets.py --require-ready`.
Its expected nonzero result currently reflects absent human-approved splits and class coverage.

**BiLSTM dataset: NOT READY**

**YOLO dataset: NOT READY**
