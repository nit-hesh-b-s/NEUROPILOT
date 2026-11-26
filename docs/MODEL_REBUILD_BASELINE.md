# NeuroPilot rebuild: verified model baseline

2026-11-26, Asia/Calcutta. Branch: codex/model-rebuild-20261126. Recovery checkpoint: 20b3e05.

## Milestone status

Initial audit completed. This is not the rebuilt release. No new production model has been trained and no cloud job has run. Existing datasets, trained models, splits, execution evidence and working interfaces remain preserved. Unit training smoke tests use explicit synthetic fixtures only.

**TRAIN/VAL INCLUDE SILVER LABELS**

## Data actually present

| Dataset | Train | Validation | Test inventory | Gold |
|---|---:|---:|---:|---:|
| Commands | 784 | 168 | 168 | 0 |
| Screenshots | 372 | 24 | 30 | 0 |

Raw commands retain 1,120 records. Existing Mind2Web metadata retains 1,009 tasks and 7,775 actions. The screenshot manifest retains 426 images. WebUI remains supplementary, unapproved data.
Fresh inspection of train/val command exports finds 95/21 groups and no shared group IDs. All train/val commands are template_generated silver. There are no structured goal/action-plan labels in the 784 training examples.
The word vocabulary has 379 entries including reserved tokens. Validation has 103 unknown tokens among 1,542 tokens (6.68%). Maximum train/val lengths are only 20/22 tokens, although inference admits up to 64.

## Fresh validation comparison

All NLP metrics below were recomputed using the same 168 silver validation examples. The original reports and checkpoints were not overwritten. Test/natural-test inputs were not loaded for inference or tuning; their counts above are inventory only.

| Model | Intent accuracy | Macro-F1 | Slot exact token-span F1 | Invalid BIO transitions |
|---|---:|---:|---:|---:|
| bilstm_s1 | 0.898810 | 0.896159 | 0.883721 | 11 |
| bilstm_s2 | 0.946429 | 0.945677 | 0.848249 | 11 |
| bilstm_s3 | 0.892857 | 0.890985 | 0.822642 | 20 |
| TF-IDF + LinearSVM | 0.892857 | 0.893667 | not applicable | not applicable |

All three fresh BiLSTM metric dictionaries exactly match the saved validation reports. Each BiLSTM has 318,872 parameters. Model hashes match their run.json provenance.
These are provisional-label validation scores, not gold test scores or independent browser task success rates.

## Why the NLP model fails on compound tasks

Observed architecture: one seven-way intent softmax, independent BIO token heads, randomly learned word embeddings and one bidirectional LSTM. It has no trained structured-goal decoder, ordered-action output, result-count/date/filter head or source selector.
Raw neural inference was repeated on the five already exposed user instructions without workflow fallback: three produced OUT_OF_SCOPE, repository discovery produced FIND_DOCUMENT, and the four-action Wikipedia task produced NAVIGATE_BACK. These are diagnostics, not an independent test set; no accuracy is claimed for them.
High confidence in one intent cannot establish coverage of a compound instruction. More epochs or weaker rejection thresholds cannot fix a missing output structure. Independent slot heads also yield invalid BIO transitions; the current metric repairs orphan I-tags and reports the count. Future evaluation should add exact character-span F1 and separately measure constrained BIO decoding.

## Recorded YOLO comparison

The audit verified the best.pt hashes against training and evaluation provenance. YOLO inference was not rerun; the table below is copied from the saved silver validation evaluations, with its origin explicit.

| Run / cohort | Images | Precision | Recall | mAP50 | mAP50-95 |
|---|---:|---:|---:|---:|---:|
| yolo_pre_v1 / all | 24 | 0.666196 | 0.571122 | 0.574112 | 0.417610 |
| yolo_pre_v1 / source_external_website | 12 | 0.390640 | 0.086837 | 0.043515 | 0.009204 |
| yolo_pre_v1 / source_local_fixture | 12 | 0.750671 | 0.608387 | 0.671609 | 0.474444 |
| yolo_random_v1 / all | 24 | 0.358700 | 0.170865 | 0.186030 | 0.100622 |
| yolo_random_v1 / source_external_website | 12 | 0.005145 | 0.037037 | 0.003316 | 0.000724 |
| yolo_random_v1 / source_local_fixture | 12 | 0.386541 | 0.197863 | 0.216771 | 0.118633 |

Training is 360 local-fixture images and only 12 external images (6 pandas documentation, 6 matplotlib documentation): 96.77% fixtures. Validation is 12 Python-documentation images and 12 local-fixture images.
For the pretrained model, external SEARCH_INPUT AP50 is 0 and LINK AP50 is 0.025410. The external cohort has no TAB, MENU or DOWNLOAD_CONTROL ground truth; their external performance cannot be established by this evaluation. Six-class IDs remain unchanged.
Training used 416-pixel images, batch 2, 30 epochs and CPU. Fixture dominance, small controls and incomplete provisional annotations are plausible contributors; causal ablations have not been run. Epoch count alone cannot demonstrate improvement.

## Hardware and environment

NVIDIA probe (memory in MiB): NVIDIA GeForce GTX 1650, 592.00, 4096, 3924.
RAM observed: 31.42 GiB total; 16.53 GiB available.
Both .venv-gpu and .venv-training report torch 2.7.1+cpu, CUDA unavailable and CUDA build None. GPU matmul was not attempted by the audit because this build has no CUDA runtime. The driver CUDA version does not make this PyTorch build GPU-capable.
The checked .venv-gpu lacks transformers, peft, trl, accelerate, bitsandbytes and gradio. Existing environments were not modified.
Plan Qwen training in a separate Linux free-GPU environment after verifying an actual allocation, matrix multiplication and memory probe. Efficient QLoRA on this 4-GiB card is not established. Cloud availability, base-model performance and local quantized inference remain untested; no paid compute is approved.

## Improvement order and stage acceptance

1. Build a separate versioned, diverse instruction dataset with validated goals/action plans, exact provenance, honest silver/gold tiers and semantic-family splits. Preserve original data and split assignments.
2. Train the lightweight BiLSTM on suitable atomic commands, not multi-step instructions mislabeled as a single action. Tune embeddings/representation, hidden size, dropout, learning rate and batching; compare multiple seeds and SVM on identical validation cohorts. Add span, OOS, calibration, spoken-style and unfamiliar-phrase metrics.
3. Evaluate Qwen2.5-1.5B-Instruct on development plans, then fine-tune LoRA/QLoRA on instruction-to-plan pairs. Compare base and adapter on frozen inputs. Enforce schema, order, quantities, filters and explicit approvals before executing actions. Never attribute Qwen outputs to BiLSTM.
4. Expand permitted screenshots toward 1,000-2,000 total as a target, using more real domains and complete control coverage. Obtain actual review decisions and independent gold domain-held-out evaluation before gold claims.
5. Retrain pretrained YOLO with suitable resolution/batch/augmentation and validation selection. Compare frozen external-site/per-class cohorts and latency; retain the old model unless measurements justify promotion.
6. Integrate trained goal inference, automatic source selection and existing Playwright/download code before replacing the default frontend. Keep Streamlit as fallback until the new Gradio interface passes Chrome acceptance.

Gold-only final model comparison is currently blocked by zero gold examples; silver development training/evaluation is permitted by gold-test policy. The dataset plan is in REBUILD_TRAINING_DATA_PLAN.md; exact current commands and pending prerequisites are in REBUILD_TRAINING_COMMANDS.md.

## Tests and evidence

31 targeted tests passed, with 5 expected CPU pinned-memory warnings. Tests cover audit test-split refusal, mixed-split refusal, checkpoint tampering, output preservation, existing training/runtime protections and the five workflow regressions. Early test setup had 20 errors from a missing basetemp parent directory; the parent was created and the same suite rerun successfully. This was not a release/full-regression run.

- reports/model_rebuild/baseline_20261126/baseline.json: initial fresh NLP metrics, recorded YOLO cohorts, hashes, counts, hardware and raw diagnostic predictions.
- reports/model_rebuild/baseline_integrity_20261126/baseline.json: final rerun with verified current dataset identities and source/input hashes; the same NLP metrics were reproduced.
- reports/model_rebuild/audit_integrity_tests_20261126.xml: 4 audit guards passed again after the identity checks were added; do not add this overlapping count to the 31-test run.
- reports/model_rebuild/audit_tests_final_20261126.xml: actual test results.
- scripts/audit_rebuild_baseline.py: reproducible audit refusing existing output directories.

## Official references checked

- [Qwen checkpoint and Apache-2.0 model card](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct).
- [Transformers Qwen2 support](https://huggingface.co/docs/transformers/v4.51.3/model_doc/qwen2).
- [PEFT quantized adapter training](https://huggingface.co/docs/peft/main/en/developer_guides/quantization).
- [Versioned TRL SFT reference](https://huggingface.co/docs/trl/v0.17.0/en/sft_trainer).

These references support the plan, not a completed installation or training run. Resolve the exact base revision and smoke-test pinned dependencies in the dedicated training environment before calling a cloud training command verified.
