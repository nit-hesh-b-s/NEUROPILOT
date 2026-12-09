# Additive React research workspace

Verified locally on 8 December 2026. Branch: `codex/react-skeuomorphic`.
Starting commit: `a79744c25802fa4a951dc25af0ab1be102c8bec5`.

## Scope and baseline

The existing frontend is Gradio (`console.py`), with a separate older Streamlit interface. Its meaningful Gradio callbacks are not public API operations. The additive React interface therefore uses a small loopback FastAPI adapter over the same `prepare`, `payload`, `worker`, collection-state loaders and presentation/file-verification helpers. Existing source adapters, inference, restricted execution, approval rules, datasets and checkpoints were not changed. No database or account system was introduced. Existing untracked manual/report packages were left intact.

Implementation plan, completed:

- [x] Inspect console controls, worker contracts, Git state and dependencies.
- [x] Create an isolated working branch and establish existing-test results.
- [x] Add the shared tactile visual system and responsive React/TypeScript shell.
- [x] Connect instruction execution, voice, approvals, source bytes, reports and restore.
- [x] Verify guards, real local browser execution, responsive layouts and build.
- [x] Record limitations, evidence and rollback commands.

Initial baseline attempts were not clean: the first reported 20 passed, 2 failed and 2 errors (temporary-directory permissions and missing fixture server). A later fixture attempt reported 22 passed / 2 failed because a sandboxed server was inaccessible. With both server and tests outside the socket-restricted sandbox, 23 passed / 1 failed: Chrome exited during the first abstract-page launch (`TargetClosedError`). These failures are retained in `reports/react_frontend/baseline*.xml`; no existing application logic was changed to mask them. The final focused release run passed all 24 original tests plus 14 adapter tests: **38 passed**, one dependency deprecation warning, exit 0, 14.16 seconds (`release_tests.xml`).

## Presentation

Pearl/blush background `#EEE5E6`, burgundy primary `#792D48`, mauve/plum navigation `#775568` → `#453645`, recessed inputs, raised buttons and softly layered cards. CSS defines shared color, radius, shadow and focus variables. System font fallbacks require no external font request. Tables scroll inside focusable regions; mobile navigation scrolls horizontally within the sidebar. Reduced-motion preferences disable transitions/animation. Status and count values come from recorded state, not generated examples or estimated progress.

## Feature parity

| Original workflow | React equivalent / operation | Effect and verification |
|---|---|---|
| Run typed instruction | Workspace → `POST /api/run` | Same CPU NLU, interpreter, schema and subprocess worker. Actual Chrome local navigation and scroll passed; raw checkpoint provenance retained. |
| Complex automatic source selection | Same `console.prepare` and worker payload | Existing Gemini integration preserved. No key available in this process; honest error and stale-result clearing verified. Live Gemini execution **not reverified**. |
| Stop | Workspace → `POST /api/stop` | Existing session-scoped process termination; Chrome feedback and worker completion verified. Completed actions/files are not undone. |
| Voice microphone / upload | Voice instruction → `POST /api/transcribe` | Same local SpeechRecognizer. Synthetic WAV upload/transcription/editing verified; physical microphone **not tested**. |
| Search result table / metadata | Collected sources | Actual recorded titles, URLs, README links, metadata and descriptions; full-collection text filter and title sorting passed in Chrome. |
| Batch approve/reject | Download manager → `POST /api/decision` | Client sends IDs and revision, never replacement URLs/destinations. Existing worker binds exact targets and byte limits. Real local two-PDF approval passed; rejection, stale IDs, overrides and replay covered by tests. |
| Download exact source bytes | Verified source files → session-bound `GET /api/files/{key}` | Existing approved-root, result binding and hash checks retained. Chrome download SHA-256 matched the original verified PDF. No new external downloads. |
| Export CSV / JSON / traces | Separate Reports & execution traces links | Existing exported files served as bytes, separate from source documents. Availability checked in Chrome. |
| Technical plan / logs | Collapsed provenance and full execution record | Actual prepared plan, raw BiLSTM prediction, result and events; no fabricated predictions or progress. |
| Resume collection | Saved collections → `POST /api/restore` | Existing validated loader/refresh. Reads a recorded collection without rerunning it or approving targets. Valid and missing-ID cases tested. |
| Instruction rules | Instruction guide | Same supported constraints and approval boundaries; navigation checked. |
| Model metrics | Model metrics → `GET /api/metrics` | Same artifact paths as Gradio; actual available validation report rendered. Silver diagnostics remain explicitly identified. |
| Auth / roles | Loopback local session | Original app has no account/role system. Random HttpOnly SameSite cookie and write token isolate new browser sessions. No public access, user roles or deployment claimed. |

## Security and state

Server binds only `127.0.0.1`. Host/origin checks, per-session write token, server-side schemas, one active task per session and revision checks protect writes. Approval IDs resolve only to current server-side exact targets. Download URLs are opaque session-bound handles and are rechecked against the original allowlist at request time. Duplicate submissions are disabled in the UI and refused server-side. Failed new instructions clear stale successful results. Browser URL/scroll context uses the original persistence helpers. API keys are never sent to React or stored in build variables.

Live in-memory sessions are lost on server restart; saved collections and retained artifacts remain on disk. This local interface is not a multi-user hosted service. Stop cannot undo completed browser operations. The original backend's source availability, interpreter accuracy and download limitations remain in effect.

## Actual verification

```powershell
.\.venv-gemini\Scripts\python.exe -m pytest tests/test_console.py tests/test_exact_downloads.py tests/test_collection_workflow.py tests/test_react_api.py -q --basetemp=.pytest_tmp/react_release --junitxml=reports/react_frontend/release_tests.xml
npm.cmd --prefix frontend run build
```

- Focused release tests: **38 passed**, exit 0, one Starlette/AnyIO deprecation warning.
- TypeScript and Vite production build: exit 0; 28 modules transformed.
- `scripts/verify_react_ui.py`: **26 passed checks**, Chrome 158.0.8127.108, exit 0; evidence in `browser_verification.json`. This creates a new explicitly fictional local fixture collection and approves local fixture PDFs only. It never calls Gemini or downloads external documents.
- Final additional browser check: no page overflow at 1920/1366/768/390; focusable internal tables, reduced motion, and Stop feedback/completion passed (`final_layout.json`). No JavaScript page errors observed.
- Genuine final screenshots: `reports/react_frontend/desktop.png`, `laptop.png`, `tablet.png`, `mobile.png`; `desktop_viewport.png` is the initial viewport. All four were visually inspected. Fictional records are visibly labelled as local test data.
- Speech limitation: synthetic Windows speech “Open Wikipedia” was recognized as **“Open Wiccupedia”**. The real transcript reaches the editable field; correction before execution passed. Exact speech wording failed the initial assertion (`browser_voice_initial.json`). The model was not changed and no physical microphone success is claimed.
- Live source/Gemini calls, remote CI, public deployment, account-role behavior and model accuracy were not tested by this frontend assignment.

To reproduce the full browser check, run the fixture and React servers in separate terminals, then:

```powershell
Add-Type -AssemblyName System.Speech
$speechTest = New-Object System.Speech.Synthesis.SpeechSynthesizer
$speechTest.SetOutputToWaveFile((Join-Path (Get-Location) 'reports/react_frontend/synthetic_open_wikipedia.wav'))
$speechTest.Speak('Open Wikipedia')
$speechTest.Dispose()
.\.venv-gemini\Scripts\python.exe scripts/verify_react_ui.py
```

The fixture server command is `.\.venv-gemini\Scripts\python.exe scripts/serve_agent_fixture.py --port 8766`. It is only required for local fixture tests.

## Launch

From a normal PowerShell terminal:

```powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv-gemini\Scripts\python.exe scripts/start_react.py --ask-key --port 7865
```

Enter the Gemini key at the hidden prompt, never in a command/instruction or chat. Open **http://127.0.0.1:7865/**. `npm ci` is only needed to install/restore locked frontend dependencies; no Python dependency installation is needed in the verified existing venv. For another environment, the additive adapter dependency entry point is `requirements-react.txt` (inherits existing console requirements).

The server currently started by this implementation has **no Gemini key**. Simple browser commands, local speech transcription, saved collections and existing reports work there. To enable complex interpretation, stop only this React server, then use the key-prompt command above. Alternatively, keep it running and launch `scripts/start_react.py --ask-key --port 7867` in your own terminal, then open http://127.0.0.1:7867/. Existing key-bearing app processes were not reused or interrupted. The launcher also respects the backend's existing environment-key configuration when `--ask-key` is omitted.

Development: keep the Python server running, then `npm.cmd --prefix frontend run dev`; open http://127.0.0.1:5173/. Vite proxies `/api` to the loopback production backend on 7865. No secrets belong in Vite environment variables.

## Files and rollback

- `frontend/`: React/TypeScript UI, CSS design system, Vite configuration and locked dependencies.
- `src/neuropilot/agent/react_api.py`: additive local adapter; existing backend modules unchanged.
- `scripts/start_react.py`: production static-server launcher and hidden optional key prompt.
- `scripts/verify_react_ui.py`, `tests/test_react_api.py`: genuine browser checks and focused transport tests.
- `requirements-react.txt`: adapter dependencies; `.gitignore`: frontend build/dependencies and test temp folder.
- `reports/react_frontend/`: test XML, actual browser results, synthetic voice fixture and screenshots.

To roll back the interface, stop only its terminal with Ctrl+C and launch the untouched fallback:

```powershell
.\.venv-gemini\Scripts\python.exe scripts/start_gemini.py --frontend console --port 7861
```

Open http://127.0.0.1:7861/. No checkout, database reset, artifact removal or model change is necessary. The new branch is additive; preserve the user's unrelated untracked reports when switching or committing work.
