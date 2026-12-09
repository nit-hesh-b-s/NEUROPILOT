# Run NeuroPilot from a GitHub checkout

NeuroPilot is a local browser research assistant. It combines a React interface,
a Python backend, trained BiLSTM inference, an external LLM interpreter,
DOM/accessibility grounding, optional YOLO grounding, and Playwright browser actions.
The Gradio console and Streamlit interface remain available as fallbacks.

## Windows setup

Install Python 3.11, Node.js 22 LTS, Git, and Google Chrome. Use a normal PowerShell
terminal. Run the following from the directory in which you want the checkout:

```powershell
git clone https://github.com/nit-hesh-b-s/NEUROPILOT.git
cd NEUROPILOT
py -3.11 -m venv .venv-gemini
.\.venv-gemini\Scripts\python.exe -m pip install --upgrade pip
.\.venv-gemini\Scripts\python.exe -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv-gemini\Scripts\python.exe -m pip install -r requirements-react.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

The dependency installation above is for a new machine. The existing prepared
workspace already has its environments, browser and assets; it does not need
reinstallation or retraining.

## Restore the existing runtime assets before executing instructions

Git excludes `artifacts/`, `data/`, model weights, virtual environments and browser
binaries. A source checkout alone can display the interface, but cannot perform
trained inference until the retained runtime files have been restored.

Copy these files from the prepared NeuroPilot workspace into the **same relative
paths** in the new checkout:

| Relative path | Purpose |
| --- | --- |
| `artifacts/phase2/selection.json` | Selects the retained model run. |
| `artifacts/phase2/bilstm_s2/best.pt` | Active BiLSTM checkpoint, including vocabulary and labels. |
| `artifacts/agent/calibration.json` | Recorded validation calibration. |
| `data/processed/training_tiered/nlp/val.jsonl` | Required validation identity check and calibration input. |
| `artifacts/phase2/yolo_pre_v1/detector/weights/best.pt` | Optional visual fallback checkpoint. |

The file sizes and SHA-256 hashes of the existing assets are in
[`RUNTIME_ASSETS.json`](RUNTIME_ASSETS.json). These assets are not generated, trained,
or downloaded by starting the app. Restore only trusted checkpoints. Preserve the
validation split and never substitute held-out test records for calibration.

Model-metric views read optional retained evaluation reports under `artifacts/`.
Saved collections and previously downloaded files also remain local, so they do
not appear automatically in a fresh checkout.

The production console uses installed Google Chrome. For separate Chromium-based
fixtures or tools, install the workspace-local Playwright browser if needed:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\.tools\browsers"
.\.venv-gemini\Scripts\python.exe -m playwright install chromium
```

## Launch

```powershell
.\.venv-gemini\Scripts\python.exe scripts/start_llm.py --port 7861
```

Enter your external LLM API key at the hidden prompt. The launcher keeps it in
process memory. Keep the terminal open and visit <http://127.0.0.1:7861/>.
Never put keys in Git, frontend variables, instructions, screenshots, or chat.
The API provider's quota and billing settings still apply.

To use the preserved Gradio interface instead:

```powershell
.\.venv-gemini\Scripts\python.exe scripts/start_llm.py --frontend console --port 7861
```

Only start one server per port. If the port is occupied, choose another port and
open that URL. Stop the corresponding server with Ctrl+C.

## Use

Enter an instruction and run it. For example:

- `Open https://en.wikipedia.org/wiki/Convolutional_neural_network and scroll down.`
- `Find two recent papers about transformer architectures, open their abstract pages, and prepare their PDFs for my approval.`
- `Find three public repositories implementing LSTM text classification and list their README links.`

Inspect the returned records and exact download targets. Select files and approve
only the requested batch. A request to find or prepare a file does not grant
download approval. Verified source files are separate from CSV/JSON/trace exports.
Source outages, login requirements, unsupported actions and unclear instructions
can still produce partial results or a refusal. This project does not promise
unrestricted autonomous operation on every website.

Optional voice support requires `requirements-voice.txt` and the retained speech
model; see [`VOICE_COMMANDS.md`](VOICE_COMMANDS.md). Typed input remains available.

## Verification and evidence

The publication-time checks are recorded in
[`GITHUB_PUBLISH_CHECKS.md`](GITHUB_PUBLISH_CHECKS.md). These are local regression
and build checks, not a new live-source benchmark or model evaluation.
The earlier browser acceptance reports remain under
`reports/FINAL_SYSTEM_VERIFICATION/`; see also
[`REACT_FRONTEND.md`](REACT_FRONTEND.md) and
[`AUTONOMY_VERIFICATION_REPORT.md`](AUTONOMY_VERIFICATION_REPORT.md).

No model is retrained, no dataset is re-downloaded, and no download is approved
merely by installing or launching this repository.
