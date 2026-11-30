# Gemini instruction interpreter

Gemini is an opt-in Google API interpreter, separate from the trained BiLSTM and the untrained Qwen adapter workflow. No model training is performed by this integration. The default Existing interpreter preserves the working application without any API call.

## Start with a local key

Create your key yourself in [Google AI Studio](https://aistudio.google.com/api-keys). Use a project with the free tier and no paid billing if you have not authorized charges. Model access, region, quota and billing are controlled by Google; the application cannot verify your project's billing tier. Do not paste keys into chat or commit them.

The dedicated environment is `.venv-gemini`. In PowerShell (no activation or PowerShell script-policy change is needed):

This environment has its own package directory, populated with independent copies of the already working `.venv-gpu` dependencies. It does not use a `.pth` link to the original environment or enable system-site-packages. No new model weights or training datasets are needed for this setup.

```powershell
Set-Location 'C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL'
.\.venv-gemini\Scripts\python.exe scripts/start_gemini.py --port 8503
```

The launcher prompts for a hidden key and runs Streamlit in the foreground. It passes the key only to the child server's environment and never stores it on disk or alters the parent terminal's environment. Stop this server with Ctrl+C. If a port is already occupied, use `--port 8504`; the launcher does not stop existing services.

The existing PowerShell launcher also uses `.venv-gemini`: `.\scripts\start_gemini.ps1 -Port 8503`. Both launchers prompt by default. To intentionally reuse a configured key without prompting, pass `--use-existing-key` to the Python launcher or `-UseExistingKey` to the PowerShell launcher.

Open [http://127.0.0.1:8503/](http://127.0.0.1:8503/) and select **Gemini API** under **Instruction interpreter**. Choose Preview, verify the selected source, interpreted topic/count and compiled instruction, then Run. File downloads still need separate exact-URL/destination confirmations.

An existing GEMINI_API_KEY or GOOGLE_API_KEY environment variable is also supported. Restart the server from the configured terminal so the server inherits it. A secrets file or .env file is not automatically loaded. The ignore rules protect common local secret files against accidental staging, but do not write keys into source files.

The default model is gemini-3.5-flash-lite, configurable with NEUROPILOT_GEMINI_MODEL. The official model page lists structured-output support and free/paid tiers. Verify access for your project; model and quota errors remain visible and do not trigger automatic model changes or repeated calls.

## Check configuration and live interpretation

Without a network request:

```powershell
.\.venv-gemini\Scripts\python.exe scripts/check_gemini.py
```

With a configured key, explicitly send one instruction to Google and print a plan preview (no browser or download execution):

```powershell
.\.venv-gemini\Scripts\python.exe scripts/check_gemini.py --live --instruction 'Find three recent research papers about CNN image classification, open their abstracts, and let me download the PDFs.'
```

The CLI must run in a terminal that has the key configured; a key typed into the foreground launcher is not persisted for other terminals.

## Supported interpretation

- Research collection: 1-5 papers, arXiv, recent-window/year/since constraints, abstract navigation, PDFs offered for approval and reports.
- Dataset collection: 1-10 matching results, Hugging Face or Kaggle, supported file formats, an optional separate file quantity, format/size comparison, exact-file approval.
- Repository discovery: GitHub, README links and supported documentation/source files.
- Document or general public search: bounded source adapters and the existing page inspection/ranking pipeline.
- Short commands and the existing bounded navigation sequence: routed unchanged through the original trained command gate/planner. The API does not override this gate.

Auto source selection uses arXiv for papers, Hugging Face for datasets, GitHub for repositories and Bing for general/document search. Explicit supported source preferences are retained in the extracted fields. A source named outside the allowlist or a constraint the executor cannot implement must stop for clarification; this is not an arbitrary-website autonomous agent.

Current unsupported requests include arbitrary download-count comparisons, generic factual synthesis, arbitrary data filters, unsupported publishers, authentication bypass, messaging, purchases, uploads and local code/file operations. These must not be silently reduced to a partial search. Relevance still uses the existing bounded topic-matching pipeline; Gemini does not invent or retrieve search results.

## Safety, privacy and provenance

Preview sends only the typed or edited transcript, defaults, the current date, system instructions and a bounded JSON schema to Google's fixed HTTPS API endpoint. It does not send recorded audio, browser content, screenshots, local files, saved datasets, cookies or credentials in the prompt. The key is an authentication header, never a URL parameter; redirects are refused. Do not enter sensitive data in a cloud-interpreted instruction.

The request has no tool declarations. Returned fields are schema validated, then compiled into a canonical instruction which must round-trip through the existing restricted planners. No generated code, arbitrary browser action, path, URL or approval is accepted. Unknown fields, invalid plans, truncated output, access/quota errors and timeouts fail closed with no silently executed fallback. The user must select Existing interpreter explicitly to use it instead.

Original instructions, actual raw BiLSTM predictions, the API model/version and compiled instructions are kept separately in collection results/traces. The API's interpreted meaning still needs user preview; schema validity does not prove semantic correctness. The integration does not claim calibrated Gemini confidence or human-gold evaluation.

Changing interpreter or editing a Gemini instruction disables a stale Run preview. File size, approved-folder, duplicate handling, file validation, archive safety and per-file approvals remain in the existing backend.

## Verification status

No GEMINI_API_KEY or GOOGLE_API_KEY was present in the implementing process. No live Gemini request or API-quality metric is claimed. Offline tests use clearly marked synthetic provider responses to verify transport handling, compilation, original five workflow compatibility, UI stale-preview protection and unchanged download gates.

Sources checked for this integration:

- [Google structured outputs](https://aistudio.google.com/docs/structured-output)
- [Google GenerateContent REST reference](https://aistudio.google.com/api-reference/generate-content)
- [Gemini 3.5 Flash-Lite model and tiers](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite)
