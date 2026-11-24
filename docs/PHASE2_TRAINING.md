# NeuroPilot Phase 2 training workflow

> S0 update (2026-11-24): the user-authorized default is now gold-test, permitting silver train/val with a mandatory banner and gold-only test evaluation. Current experiments use data/processed/training_tiered/. The strict gold-only workflow below remains available. See [S0_REPORT.md](S0_REPORT.md) for actual runs and validation results.


Phase 2 model implementation is available. **Production training is blocked until genuine reviewer
decisions satisfy the existing approval gate.** Current approved counts are zero commands, zero images
and zero boxes. Provisional data cannot replace the approved inputs. No production model has been trained.

Run the following PowerShell commands from:

```powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
```

## Implemented components

| Component | Entry point | Behavior |
|---|---|---|
| Joint intent/BIO model | `scripts/train_bilstm.py` | Trainable embedding 128; one BiLSTM layer, hidden size 128 per direction; external dropout; seven intent and 17 token labels |
| NLP evaluation | `scripts/evaluate_bilstm.py` | Intent accuracy, fixed-seven-class macro F1, confusion matrix, exact slot-entity precision/recall/F1, token accuracy, invalid BIO transitions |
| Six-class YOLO11 nano | `scripts/train_yolo.py` | Packaged architecture with random initialization; optional existing local weights |
| Visual evaluation | `scripts/evaluate_yolo.py` | Detection and per-class AP metrics, separate real/synthetic sources and frozen page-family groups |
| Gate/provenance | `scripts/phase2_runtime.py` | Fresh receipt, source and artifact validation before ML imports; data identity and checkpoint hashes |

The BiLSTM packs variable-length sequences. Padded slot targets are -100; O=0 is a valid loss target.
Vocabulary and mappings come exclusively from the approved export. Overlength sequences fail explicitly,
without truncating annotations. AdamW, deterministic seeds, gradient clipping and early stopping are
implemented. Checkpoint selection averages validation intent macro F1 and exact entity F1; training
never evaluates test examples. An orphan/type-changing I starts a new entity for scoring and increments
the invalid-transition count. There is no CRF decoder.

YOLO uses the six frozen class IDs. The baseline starts at image size 640, batch 2 and Windows workers 0,
with flips, mosaic, mixup, rotation and geometric scaling disabled. AMP is off to avoid a reference-model
download during AMP checks. Sync and external integrations are off. The bundled matplotlib DejaVu font
supplies the plotting fallback locally. No pretrained checkpoint is needed; random initialization on
this small dataset is a baseline, not an accuracy guarantee.

Ultralytics writes label caches even when image caching is off. The wrapper copies approved visual data
inside each run and changes only that copy's YAML root. Evaluation verifies all copied inputs against
the canonical export; caches cannot alter the approved source files.

## Environment

The dataset `.venv` is preserved. The separate `.venv-training` contains Python 3.11.9,
torch 2.7.1+cpu, torchvision 0.22.1+cpu and ultralytics 8.3.156. These are tested reproducibility
baselines, not latest-version claims. Direct pins are in `requirements-training.txt`; all installed
versions are in `requirements-training.lock.txt`.

To recreate the CPU environment when needed:

```powershell
.\.venv\Scripts\python.exe -m venv .venv-training
.\.venv-training\Scripts\python.exe -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv-training\Scripts\python.exe -m pip install -r requirements-training.lock.txt
.\.venv-training\Scripts\python.exe -m pip check
```

Hardware verified by `nvidia-smi`: GTX 1650, 4096 MiB, driver 592.00, compute capability 7.5.
Installed torch is CPU-only. CUDA execution, VRAM use and GPU throughput remain untested.
The commands below use the installed CPU environment. Verify a compatible CUDA build before choosing
BiLSTM `--device cuda:0` or YOLO `--device 0`. Do not apply the CPU lock over a CUDA environment.

## Finish actual human review

Start the existing server if needed:

```powershell
.\.venv\Scripts\python.exe scripts/serve_review.py --port 8765
```

Open [the review interface](http://127.0.0.1:8765/data/interim/annotation_review/index.html) in a Windows
browser. Enter your actual reviewer name. Prioritize 168 NLP test and 168 validation records, then
30 visual test and 24 validation images, then training. Check every image for missing controls as well
as proposed boxes. Accept, correct or reject; keep splits unchanged. Export real decisions.
Browser drafts do not count as imported approvals.

From a second PowerShell window, import exports using the appropriate tool:

```powershell
# Replace example paths with your actual exported decision files.
.\.venv\Scripts\python.exe scripts/review_commands.py --decisions 'C:\path\to\nlp-decisions.json'
.\.venv\Scripts\python.exe scripts/review_annotations.py --decisions 'C:\path\to\vision-decisions.json'
.\.venv\Scripts\python.exe scripts/prepare_nlp.py
.\.venv\Scripts\python.exe scripts/prepare_yolo.py
.\.venv\Scripts\python.exe scripts/export_approved_datasets.py --require-ready
```

See `docs/QA_REVIEW_WORKFLOW.md` for mixed exports, stale fingerprints and draft restoration.
WebUI stays supplementary; its role mappings are not primary gold labels. No public re-download is needed.

## Check and train after approval

Each model can proceed when its own gate passes. The check commands work without torch in the dataset
environment as well. They currently exit 1 with missing-approval reasons. A successful check validates
the dataset, not model accuracy or hardware performance.

```powershell
.\.venv-training\Scripts\python.exe scripts/train_bilstm.py --check
if ($LASTEXITCODE -eq 0) {
    .\.venv-training\Scripts\python.exe scripts/train_bilstm.py --output artifacts/phase2/bilstm_v1
}
.\.venv-training\Scripts\python.exe scripts/train_yolo.py --check
if ($LASTEXITCODE -eq 0) {
    .\.venv-training\Scripts\python.exe scripts/train_yolo.py --output artifacts/phase2/yolo_v1
}
```

Training rechecks the gate independently. Outputs must be a new subdirectory of `artifacts/phase2/`;
existing runs cannot be overwritten or resumed by these baseline wrappers. Use a new run name for
another experiment. Settings are in `configs/bilstm.yaml` and `configs/yolo.yaml`.
Optional YOLO initialization accepts `--weights 'C:\path\to\existing-local-model.pt'` with recorded
SHA-256; remote names and URLs are rejected. The default builds the packaged architecture from scratch.

BiLSTM writes `best.pt`, epoch history and `run.json`. YOLO writes its detector outputs under `detector/`,
selected weights at `detector/weights/best.pt`, and provenance in `run.json`. Neither trainer computes
test accuracy. First assess the fixed selected checkpoints on validation:

```powershell
.\.venv-training\Scripts\python.exe scripts/evaluate_bilstm.py --run artifacts/phase2/bilstm_v1 --split val
.\.venv-training\Scripts\python.exe scripts/evaluate_yolo.py --run artifacts/phase2/yolo_v1 --split val
```

After choosing settings using validation only and fixing the evaluation protocol:

```powershell
.\.venv-training\Scripts\python.exe scripts/evaluate_bilstm.py --run artifacts/phase2/bilstm_v1 --split test
.\.venv-training\Scripts\python.exe scripts/evaluate_yolo.py --run artifacts/phase2/yolo_v1 --split test
```

Report real NumPy pages separately from synthetic challenges. Synthetic coverage does not establish
generalization to unfamiliar websites. Evaluators reject changed dataset identities or checkpoint
hashes. YOLO preserves existing evaluation outputs by refusing to overwrite their directory.

## Verification

```powershell
New-Item -ItemType Directory -Path test-results -Force | Out-Null
.\.venv-training\Scripts\python.exe -m pytest -q --basetemp=test-results/phase2-check --junitxml reports/validation/phase2_pytest.xml
.\.venv\Scripts\python.exe scripts/validate_datasets.py
```

Use a new `--basetemp` name when preserving earlier test artifacts. Existing `.tools/browsers` Chromium
is reused. Neural tests need `.venv-training`; the dataset environment skips those optional tests.
Synthetic checks use only independent temporary fixtures, including a two-epoch tiny BiLSTM and a
one-epoch 64-pixel YOLO run. Their weights and metrics are test artifacts, never real approvals or
deliverable models. Actual verification results are in `docs/PHASE2_IMPLEMENTATION_REPORT.md`.

Implementation references: [PyTorch versioned installation](https://pytorch.org/get-started/previous-versions/),
[LSTM](https://docs.pytorch.org/docs/2.7/generated/torch.nn.LSTM.html),
[YOLO11](https://docs.ultralytics.com/models/yolo11/),
[training](https://docs.ultralytics.com/modes/train/) and
[validation](https://docs.ultralytics.com/modes/val/).
