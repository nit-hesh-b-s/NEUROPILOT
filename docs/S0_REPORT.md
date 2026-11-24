# S0 report — 2026-11-24

**TRAIN/VAL INCLUDE SILVER LABELS**

Validation-only experiments on provisional labels. No human approvals or reviewer identities were created.
No test inference or test metrics were run. Trainers and model selection receive train/validation inputs only.
The existing structural/unit suite remains separate from real model evaluation.

## Label policy and actual data

The new default is gold-test: train/val allow gold and silver; test or natural_test evaluation refuses any silver record.
Strict remains available and requires gold throughout. Gold is derived from actual recorded review receipts; a claimed tier never grants approval.
The strict gold export remains preserved. The separate training_tiered export contains no test files.

| Split | NLP gold | NLP silver | Vision gold | Vision silver |
|---|---:|---:|---:|---:|
| train | 0 | 784 | 0 | 372 |
| val | 0 | 168 | 0 | 24 |
| test | 0 | 168 | 0 | 30 |

Test rows above are inventory only, excluded from training exports. Per-split tiers and the silver banner are stored in every run.json.
Original raw files and frozen group/split assignments were not reassigned. WebUI remains supplementary.

## Measured NLP validation results

| Run | Seed | Best epoch | Intent accuracy | Intent macro F1 | Slot entity F1 | Joint selection score |
|---|---:|---:|---:|---:|---:|---:|
| bilstm_s1 | 20261112 | 26 | 0.8988 | 0.8962 | 0.8837 | 0.8899 |
| bilstm_s2 | 20261113 | 23 | 0.9464 | 0.9457 | 0.8482 | 0.8970 |
| bilstm_s3 | 20261114 | 24 | 0.8929 | 0.8910 | 0.8226 | 0.8568 |

Selected bilstm_s2 by the mean of validation intent macro F1 and exact slot-entity F1. All seeds used CPU.
TF-IDF + LinearSVM selected C=1.0 from [0.1, 1.0, 10.0] using validation only: accuracy 0.8929, intent macro F1 0.8937.
TF-IDF and the token vocabulary were fitted on training only. SVM is an intent-only baseline.
Best checkpoints, validation predictions and full per-class metrics are under artifacts/phase2/.

## YOLO validation and progress

| Run | Initialization | Status | Completed epochs | Val mAP50 | Val mAP50–95 | Metric source |
|---|---|---|---:|---:|---:|---|
| yolo_pre_v1 | local_weights | completed | 30 | 0.5741 | 0.4176 | selected best checkpoint, explicit validation |
| yolo_random_v1 | random_from_packaged_yaml | completed | 30 | 0.1860 | 0.1006 | selected best checkpoint, explicit validation |

Both YOLO runs use the same silver train/val data and seed, CPU image size 416, batch 2, up to 30 epochs, patience 15.
Flips and rotation are zero; translate=0.04, scale=0.15, HSV=(0.008,0.2,0.15). GPU config is 640 pixels/up to 60 epochs but was not used.
They run as detached Windows processes (nohup equivalent), with stdout/stderr logs in artifacts/phase2/logs/.
Only validation selects best checkpoints. No test split is present in the staged training YAML or image/label folders.

### yolo_pre_v1 validation cohorts

| Cohort | Images | mAP50 | mAP50–95 |
|---|---:|---:|---:|
| source_external_website | 12 | 0.0435 | 0.0092 |
| source_local_fixture | 12 | 0.6716 | 0.4744 |

### yolo_random_v1 validation cohorts

| Cohort | Images | mAP50 | mAP50–95 |
|---|---:|---:|---:|
| source_external_website | 12 | 0.0033 | 0.0007 |
| source_local_fixture | 12 | 0.2168 | 0.1186 |

Selected detector: yolo_pre_v1, comparing validation mAP50–95 only. Within each run Ultralytics uses its validation fitness.
Real external-site validation and synthetic validation are reported separately above.
Cohort AP uses classes with ground-truth support in that cohort; full per-class results and missing-class lists are preserved in the JSON outputs.

## GPU attempt, actual errors and dependencies

A separate .venv-gpu was created; the existing environment installations were left unchanged.
Tried torch 2.7.1 cu118, then cu126. Both large wheel downloads were interrupted under the total 20-minute setup limit.
Actual setup interval: 2026-11-24T15:58:09Z to 2026-11-24T16:17:32.229246+00:00.
The first import probe returned ModuleNotFoundError: No module named torch because installation had not completed.
The new environment was then completed with CPU fallback dependencies: torch 2.7.1+cpu, torchvision 0.22.1+cpu,
ultralytics 8.3.156, scikit-learn 1.6.1, streamlit 1.45.1 and playwright 1.60.0.
Actual fallback CUDA availability: False. GPU matmul attempt: AssertionError: Torch not compiled with CUDA enabled.
Hardware/VRAM from nvidia-smi: NVIDIA GeForce GTX 1650, 592.00, 4096 MiB, 3927 MiB. No GPU performance or CUDA compatibility result is claimed.
Dependency check passed; the exact fallback package set is requirements-s0.lock.txt.
No application or Streamlit UI was developed. Existing browser binaries are reused.

## Pretrained checkpoint and license

Official checkpoint source: https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt
SHA-256: 0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1
Ultralytics YOLO11 AGPL-3.0 note: https://www.ultralytics.com/license . The hash and license note are also in run.json.
The checkpoint was downloaded once and reused; model artifacts are excluded from Git.

## Human natural-test template and pending work

The file data/raw/natural_test/commands.csv has the command,intent,slots header and 0 nonempty command records.
The user requested about 100 human-written commands, including about 15 OUT_OF_SCOPE; these are targets, not completed annotations.
No natural commands or human names were invented. Enter actual command text, intent and JSON slot spans; OUT_OF_SCOPE uses [].
Offsets count Unicode characters, [start,end). Import only after filling and actually reviewing the file:

    .\.venv-gpu\Scripts\python.exe scripts/import_natural_test.py --input data/raw/natural_test/commands.csv --reviewer "YOUR ACTUAL NAME"
    .\.venv-gpu\Scripts\python.exe scripts/export_approved_datasets.py --tier-policy gold-test

The importer validates spans and intent/slot semantics, refuses duplicates against existing commands, requires a nonempty actual reviewer name,
and stores gold records separately at data/interim/annotation_review/natural_test.jsonl. It never adds them to train/val.
No natural-test import or test evaluation was performed in this assignment. Existing primary test candidates remain silver.
Gold test review and the human-written natural test remain pending. Validation agreement on generated/synthetic labels is not a gold-standard generalization result.

## Tests and evidence

Full suite: 101 tests, 0 failures, 0 errors, 0 skipped; 99.065 seconds.
The run emitted five CPU pinned-memory warnings. Added checks cover silver-test refusal, silver train/val plus gold test acceptance, strict rejection,
tier tampering, test-image/tokenization/staging isolation, empty natural templates, real-receipt imports, training-only SVM vocabulary, and validation YAML without train/test aliases.
An early added cohort test had a malformed YAML fixture; it was corrected before the successful final full-suite run.
Evidence: reports/validation/s0_final_pytest.xml, s0_gpu_setup.json, s0_results.json; artifacts/phase2/*/run.json and validation outputs.
Synthetic unit/integration fixtures are never represented as actual human approvals or real model validation metrics.

## Commands executed

    .\.venv\Scripts\python.exe scripts/export_approved_datasets.py --tier-policy gold-test
    .\.venv-training\Scripts\python.exe scripts/train_bilstm.py --seed 20261112 --output artifacts/phase2/bilstm_s1
    .\.venv-training\Scripts\python.exe scripts/train_bilstm.py --seed 20261113 --output artifacts/phase2/bilstm_s2
    .\.venv-training\Scripts\python.exe scripts/train_bilstm.py --seed 20261114 --output artifacts/phase2/bilstm_s3
    .\.venv-gpu\Scripts\python.exe scripts/train_baseline_svm.py --output artifacts/phase2/svm_v1
    .\.venv-training\Scripts\python.exe scripts/train_yolo.py --config configs/yolo_cpu.yaml --weights yolo11n.pt --output artifacts/phase2/yolo_pre_v1
    .\.venv-training\Scripts\python.exe scripts/train_yolo.py --config configs/yolo_cpu.yaml --output artifacts/phase2/yolo_random_v1
    .\.venv-gpu\Scripts\python.exe -m pytest -q --basetemp=test-results/s0-final-suite --junitxml reports/validation/s0_final_pytest.xml

All training invocations default to gold-test. The actual detached launch arguments also explicitly passed this policy.
Only val evaluators were invoked. Choose fresh output names for another run; existing runs are preserved.

Report generated from actual artifacts at 2026-11-24T17:20:19.702936+00:00.
