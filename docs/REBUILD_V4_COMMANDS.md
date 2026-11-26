# Rebuild v4 commands

Run in PowerShell from the existing repository. Current artifacts are already generated/trained; use fresh names for a reproduction.

```powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
git switch codex/model-rebuild-20261126
.\.venv-gpu\Scripts\python.exe scripts/validate_rebuild_dataset.py --data data/processed/rebuild_v4 --report reports/model_rebuild/data_v4_quality_repeat.json
```

Actual training invocation used (already completed; do not rerun into the same folder):

```powershell
.\.venv-gpu\Scripts\python.exe scripts/train_rebuild_bilstm.py --data data/processed/rebuild_v4 --output artifacts/model_rebuild/bilstm_v4
```

A deliberate repeat requires a fresh output such as bilstm_v4_repeat01. It reads train/val only. Do not use the already viewed silver diagnostic to tune another model. Obtain a new locked independent evaluation set for subsequent development.

The one-time diagnostic invocation actually executed was:

```powershell
.\.venv-gpu\Scripts\python.exe scripts/train_rebuild_bilstm.py --data data/processed/rebuild_v4 --output artifacts/model_rebuild/bilstm_v4 --evaluate --silver-diagnostic
```

It now refuses to overwrite the diagnostic. This separate silver-development tool does not weaken the original gold-test gate.

Qwen local data/hardware validation (no model download):

```powershell
.\.venv-gpu\Scripts\python.exe scripts/train_qwen_goals.py --stage check --data data/processed/qwen_rebuild_v4 --output artifacts/model_rebuild/qwen_v4_preflight
```

For actual fine-tuning, open notebooks/NeuroPilot_Qwen_QLoRA.ipynb in a fresh free Colab/Kaggle GPU runtime and upload artifacts/model_rebuild/qwen_rebuild_v4_cloud_bundle.zip. All notebook cells are unexecuted at delivery. The pinned GPU installation and base/train/adapter commands are included in the notebook.

Equivalent commands after unpacking the verified bundle in the cloud and installing its dependencies:

```bash
python train_qwen_goals.py --stage check --data data --output output
python train_qwen_goals.py --stage base --data data --output output --eval-limit 128
python train_qwen_goals.py --stage train --data data --output output --epochs 3
python train_qwen_goals.py --stage adapter --data data --output output --eval-limit 128
```

Resume an interrupted run using the actual saved checkpoint path:

```bash
python train_qwen_goals.py --stage train --data data --output output --epochs 3 --resume output/checkpoints/checkpoint-N
```

Replace N with a checkpoint that actually exists. Preserve output and its original base evaluation. No cloud or local fine-tuning is claimed until training_report.json records an actual completed run and adapter hashes.

Prepare the collected visual proposals and preserve any reviewer edits:

```powershell
.\.venv-gpu\Scripts\python.exe scripts/prepare_rebuild_vision_review.py --data data/raw/rebuild_vision_v1 --output data/interim/rebuild_vision_v1 --report reports/model_rebuild/vision_v1_verified_repeat.json
```

Do not train YOLO yet: all current proposals are unapproved, three classes are absent, and completeness/duplicate flags remain. No approved training YAML is exported.

Regression command actually passed:

```powershell
.\.venv-gpu\Scripts\python.exe -m pytest -q --basetemp=C:/tmp/neuropilot-rebuild-regression-20261126-final --junitxml=reports/model_rebuild/full_regression_final_20261126.xml
```

For repeats use a fresh temporary/report name. The full result was 223 passed with 5 CPU pinned-memory warnings.
