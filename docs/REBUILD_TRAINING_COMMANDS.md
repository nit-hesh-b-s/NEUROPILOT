# Audit and exact current training commands

Run from the existing repository in Windows PowerShell:

```powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
git switch codex/model-rebuild-20261126
```

## Reproduce the audit without training

Use a fresh output name; prior evidence is never overwritten.

```powershell
.\.venv-gpu\Scripts\python.exe scripts/audit_rebuild_baseline.py --output reports/model_rebuild/baseline_repeat_01
.\.venv-gpu\Scripts\python.exe scripts/train_bilstm.py --check --tier-policy gold-test
.\.venv-gpu\Scripts\python.exe scripts/train_yolo.py --check --tier-policy gold-test
nvidia-smi
```

The audit actually ran at baseline_20261126 and both training checks passed. These commands do not start training. The test inventory remains silver and cannot be evaluated as gold.

## Optional reproduction of legacy baselines

These commands would start CPU training on the CURRENT legacy silver train/validation data. They were not executed as rebuild experiments. They do not train improved models on expanded data. All outputs must be fresh.

```powershell
.\.venv-gpu\Scripts\python.exe scripts/train_bilstm.py --config configs/bilstm.yaml --device cpu --tier-policy gold-test --seed 20261112 --output artifacts/phase2/rebuild_legacy_s1
.\.venv-gpu\Scripts\python.exe scripts/train_bilstm.py --config configs/bilstm.yaml --device cpu --tier-policy gold-test --seed 20261113 --output artifacts/phase2/rebuild_legacy_s2
.\.venv-gpu\Scripts\python.exe scripts/train_bilstm.py --config configs/bilstm.yaml --device cpu --tier-policy gold-test --seed 20261114 --output artifacts/phase2/rebuild_legacy_s3
.\.venv-gpu\Scripts\python.exe scripts/train_baseline_svm.py --tier-policy gold-test --seed 20261112 --output artifacts/phase2/rebuild_legacy_svm
.\.venv-gpu\Scripts\python.exe scripts/evaluate_bilstm.py --run artifacts/phase2/rebuild_legacy_s1 --split val --tier-policy gold-test
.\.venv-gpu\Scripts\python.exe scripts/evaluate_bilstm.py --run artifacts/phase2/rebuild_legacy_s2 --split val --tier-policy gold-test
.\.venv-gpu\Scripts\python.exe scripts/evaluate_bilstm.py --run artifacts/phase2/rebuild_legacy_s3 --split val --tier-policy gold-test
.\.venv-gpu\Scripts\python.exe scripts/train_yolo.py --config configs/yolo_cpu.yaml --weights artifacts/weights/yolo11n.pt --device cpu --tier-policy gold-test --output artifacts/phase2/rebuild_legacy_yolo
.\.venv-gpu\Scripts\python.exe scripts/evaluate_yolo.py --run artifacts/phase2/rebuild_legacy_yolo --split val --tier-policy gold-test
```

The local pretrained YOLO checkpoint is already acquired and hash-recorded; these commands need no new weights download. Existing AGPL-3.0 attribution applies.

## Improved-model and cloud commands: pending prerequisites

No expanded training dataset, Qwen adapter or improved YOLO checkpoint has been created at this audit milestone. There is no truthful verified expanded-data/Qwen training command yet. The existing trainers do not expose a separate data-root override.

First implement and validate the versioned export and explicit dataset-root/manifest input. Then produce exact commands targeting that frozen dataset. Tune representation/embedding, hidden size, dropout, learning rate and batching; run at least three seeds for shortlisted BiLSTM configurations, selected on validation only.

For Qwen2.5-1.5B-Instruct, prepare a separate Linux free-GPU environment. Resolve and pin the base revision and compatible Transformers/TRL/PEFT/Accelerate/bitsandbytes packages; run device and dependency smoke tests; export train/validation inputs; measure base-model planning; train/resume an adapter; export and hash artifacts; compare frozen evaluation IDs.

Candidate starting settings are PROPOSALS, not tested results: NF4 with double quantization, LoRA rank 16/alpha 32/dropout 0.05, maximum sequence length 1,536, batch 1, gradient accumulation 16, learning rate 2e-4. Dtype and batch depend on a real cloud GPU memory probe.

No cloud job has run. No paid compute is approved. Do not modify the working app environment. Gold-only final testing remains blocked by absent gold examples. Do not report a planned notebook, an installation or a synthetic smoke test as actual model improvement.

## Targeted verification

```powershell
New-Item -ItemType Directory -Path artifacts/model_rebuild -Force | Out-Null
.\.venv-gpu\Scripts\python.exe -m pytest tests/test_rebuild_baseline.py tests/test_phase2_runtime.py tests/test_bilstm_training.py tests/test_yolo_training.py tests/test_baseline_svm.py tests/test_five_workflows.py -q --basetemp=artifacts/model_rebuild/audit_tests_repeat_01 --junitxml=reports/model_rebuild/audit_tests_repeat_01.xml
```

Actual final audit run: 31 passed, 5 CPU pinned-memory warnings. Synthetic training tests do not modify production checkpoints. Full regression and Chrome release acceptance belong to the later release checkpoint.
