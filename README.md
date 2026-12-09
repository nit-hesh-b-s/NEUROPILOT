# NeuroPilot

A local browser research assistant with a React interface, Python backend,
BiLSTM inference, external LLM planning, DOM/accessibility grounding, optional
YOLO detection, and Playwright browser execution. Typed and voice commands share
validated plans. Downloads require approval of exact source URLs and destinations.

## Install on Windows

Requirements: Python 3.11, Node.js 22 LTS, Git, and Google Chrome.
Open PowerShell and run:

```powershell
git clone https://github.com/nit-hesh-b-s/NEUROPILOT.git
cd NEUROPILOT
py -3.11 -m venv .venv-gemini
.\.venv-gemini\Scripts\python.exe -m pip install --upgrade pip
.\.venv-gemini\Scripts\python.exe -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv-gemini\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

The existing prepared workspace already contains its environment and runtime
assets. Do not reinstall or retrain models just to start that workspace.

## Restore runtime assets

Model weights and datasets are not distributed through Git. A new checkout can
serve the interface but needs the trusted retained files below before it can run
trained inference. Copy them from the prepared workspace into the same relative
paths in your checkout:

| File | Purpose |
| --- | --- |
| `artifacts/phase2/selection.json` | Retained model selection. |
| `artifacts/phase2/bilstm_s2/best.pt` | Active BiLSTM checkpoint, vocabulary and labels. |
| `artifacts/agent/calibration.json` | Recorded validation calibration. |
| `data/processed/training_tiered/nlp/val.jsonl` | Validation identity check required by the loader. |
| `artifacts/phase2/yolo_pre_v1/detector/weights/best.pt` | Optional visual fallback checkpoint. |

Expected sizes and SHA-256 hashes are in [runtime-assets.json](runtime-assets.json).
The validation file is required even when a calibration cache exists. Never
substitute test samples or untrusted checkpoint files. Starting the app does not
train models or download training datasets.

The console uses installed Google Chrome. If you specifically need bundled
Chromium for a browser configuration, install it locally:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\.tools\browsers"
.\.venv-gemini\Scripts\python.exe -m playwright install chromium
```

## Run

From the project directory:

```powershell
.\.venv-gemini\Scripts\python.exe scripts/start_llm.py --port 7861
```

Enter your LLM API key at the hidden prompt, keep the terminal open, and visit
**http://127.0.0.1:7861/**. Keys stay in process memory; never add them to Git,
frontend settings, instructions, or screenshots. Provider quota and billing still
apply. The app binds only to localhost.

The retained Gradio interface is available with:

```powershell
.\.venv-gemini\Scripts\python.exe scripts/start_llm.py --frontend console --port 7861
```

Use another port if one server is already running. Stop its terminal with Ctrl+C.
A Streamlit fallback is available through `scripts/start_gemini.py --frontend streamlit --port 8503`
using the same environment and hidden key entry.

## Use

Submit an instruction, inspect the actual records and progress, then approve
selected files only after reviewing their exact targets. Examples:

- `Open https://en.wikipedia.org/wiki/Convolutional_neural_network and scroll down.`
- `Find two recent papers about transformer architectures, open their abstracts, and prepare their PDFs for my approval.`
- `Find three public repositories implementing LSTM text classification and list their README links.`

Downloaded source files are separate from CSV, JSON, and trace exports.
Unavailable sources, API limits, authentication, ambiguous requests, or unsupported
operations can result in partial outcomes or a refusal. This is a bounded local
assistant, not unrestricted automation of every website.

## Optional voice support

```powershell
.\.venv-gemini\Scripts\python.exe -m pip install -r requirements-voice.txt
.\.venv-gemini\Scripts\python.exe scripts/setup_voice_model.py
```

The setup command downloads the local speech model if absent. Record or upload
audio, transcribe locally, correct the text, then explicitly execute it. Typed
input remains available without the speech model.

## Repository layout

- `frontend/`: React/TypeScript source and dependency lockfile.
- `src/neuropilot/`: browser agent, interpretation, planning, grounding, file handling and local API.
- `scripts/`: launchers, browser worker, speech setup and helpers required by inference.
- `requirements.txt`, `requirements-voice.txt`: runtime dependencies.
- `runtime-assets.json`: hashes of separately restored runtime assets.

Some retained helper filenames include `training`: their checkpoint loader and
YOLO initialization are imported at runtime. They are not training entry points.
The published tree excludes reports, test suites/data, screenshots, notebooks,
dataset-acquisition scripts, model-training CLIs and generated builds. The earlier
full workspace remains recoverable from Git history. Local `artifacts/` contains
saved collections, downloads and optional metric files; these are not uploaded.
