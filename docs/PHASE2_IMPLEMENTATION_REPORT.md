# Phase 2 implementation and verification — 2026-11-18

The BiLSTM and YOLO11 nano training/evaluation code is implemented and tested with independent synthetic
fixtures. **Production training is blocked by missing human approvals.** No provisional annotation was
approved automatically, no pretrained weights were downloaded and no production NeuroPilot model was trained.
No browser agent, planner or application was developed.

## Dataset state

| Dataset | Candidate records | Recorded human decisions / approvals | Approved train / val / test |
|---|---:|---|---|
| NLP | 1,120 commands | 0 / 0 | 0 / 0 / 0 |
| Custom visual | 426 images, 8,434 proposed boxes | 0 reviewed images, 0 approved images/boxes | 0 / 0 / 0 |
| Mind2Web | 1,009 tasks, 7,775 actions | Supplementary; unchanged | Original official training subset |
| WebUI | 300 images, 2,837 proposed mappings | No approved primary labels; unchanged | Excluded from primary training |

Candidate assignments remain NLP 784/168/168 and vision 372/24/30. All existing raw acquisitions,
labels, review history and group assignments were preserved. The 80 semantic command flags still need
review. Every primary record needs an actual recorded accept/edit/reject decision. Approved split
populations, all seven training intents and all six visual classes in each split are still required.

## Delivered code

The joint BiLSTM has packed variable-length inputs, explicit token/slot alignment, masked padding,
training-only vocabulary, validation-only selection, early stopping, deterministic seeds, gradient
clipping, saved mappings/checkpoint provenance and exact entity metrics. Its separate evaluator reports
validation or explicitly selected test metrics and refuses changed datasets/checkpoints.

The detector wrapper uses the packaged six-class YOLO11 nano setup with configurable CPU/GPU device,
local-only optional weights, conservative UI augmentations and fixed split references. Source, synthetic
and page-family cohorts are reported separately. Writable dataset copies keep Ultralytics label caches
out of canonical exports. The default starts randomly, without acquiring pretrained models.

Both training entry points recompute the existing receipt/source/artifact gate before importing torch
or Ultralytics. Their actual `--check` invocations each exited **1**, with the missing-approval reasons.
They cannot create a real run on the current dataset. Outputs cannot overwrite datasets or earlier runs.

## Actual verification

- Full pytest suite: **90 passed, 0 failed, 0 errors, 0 skipped**, 55.71 seconds.
- Five warnings: the synthetic YOLO CPU loader requested pinned memory with no accelerator; no test failed.
- Existing seven Chromium review-interface tests passed, covering corrections, drawing, accept/reject,
  export/import, drafts, zoom, slot edits and approval-dashboard reconciliation.
- BiLSTM checks exercised actual forward/backward gradients, padding invariance, a tiny two-epoch fit,
  validation selection without test reads, and checkpoint reload with identical predictions.
- YOLO checks exercised an actual six-class forward/backward pass, a one-epoch 64-pixel temporary
  synthetic integration run, checkpoint creation, cohort evaluation and untouched canonical test inputs.
- Synthetic metrics and weights are test artifacts only; they do not measure NeuroPilot accuracy.
- Dataset validation: **0 errors**, covering all 1,120 commands, 426 screenshots, 1,009 Mind2Web tasks
  and 300 WebUI images, including structural/BIO alignment, split leakage and YOLO geometry checks.
- Isolated training environment dependency check: **No broken requirements found**.
- Preservation audit: 5,293 original data files inventoried; source hashes and established assignments
  remained unchanged. The only permitted derived change is regeneration of the approval manifest.

Evidence: `reports/validation/phase2_pytest.xml`, `phase2_status.json`, `phase2_preservation.json`,
`phase2_preservation_baseline.json`, `datasets.json`, and the current approval manifest.
The early targeted test attempt is retained as `phase2_initial_test_attempt.xml`; its settings-path
failure was fixed before the successful full run. Interrupted/sandbox setup attempts are not reported
as completed suites. The final successful run used workspace-local temporary files.

## Environment and limits

The original dataset environment and processing scripts are preserved. New `.venv-training` uses
Python 3.11.9, torch 2.7.1+cpu, torchvision 0.22.1+cpu and ultralytics 8.3.156, with a full version lock.
Physical hardware is GTX 1650, 4 GB, driver 592.00, compute capability 7.5. CUDA and real-dataset VRAM
requirements remain untested. There are no real training accuracy, mAP, F1 or throughput measurements.
Small synthetic class coverage must not be presented as generalization to unseen websites.

Use [the launch, review and training commands](PHASE2_TRAINING.md). Finish actual human reviews and
import the exported decisions; then rerun the approval gate. No further downloads are needed to review.
Phase 2 implementation is delivered; production training and final model evaluation remain pending.

**BiLSTM dataset: NOT READY**

**YOLO dataset: NOT READY**
