# GitHub publication checks — 9 December 2026

The working source was prepared for `nit-hesh-b-s/NEUROPILOT` from the existing
`codex/final-complex-verification-20261209` branch. Existing commit history is
preserved. Publication does not retrain models or rerun large live benchmarks.

## Regression tests

```powershell
.\.venv-gemini\Scripts\python.exe -m pytest tests/test_console.py tests/test_exact_downloads.py tests/test_collection_workflow.py tests/test_react_api.py tests/test_ieee_fixes.py tests/test_agent.py tests/test_gemini_launcher.py -q -x --basetemp=.pytest_tmp/github_publish_verified --junitxml=artifacts/logs/github_publish_tests.xml
```

Actual result: **60 passed, 1 warning, 18.33 seconds, exit code 0**.
The warning is a Starlette test-client dependency deprecation for the AnyIO
`BlockingPortal` alias. Tests cover the retained console, exact-file binding,
collection behavior, React transport/session/approval guards, visual-label
regressions, planner/inference behavior, and launcher handling.

The first sandboxed attempt was interrupted after failures and a stall. The
completed run above executed outside that sandbox. No failing assertions were
removed or changed to obtain the passing result. Test XML remains local under
the ignored `artifacts/` directory.

## Frontend build

```powershell
npm.cmd --prefix frontend run build
```

Actual result: **exit code 0**. TypeScript checking passed; Vite 7.3.8 built the
production frontend and transformed 28 modules. Generated `frontend/dist/` and
`frontend/node_modules/` are excluded; sources and the dependency lockfile are
included.

## Publication scope

- Includes the existing backend, training/preprocessing tools, tests, fixtures,
  documentation, React source, launcher, dependency manifests and final paper
  and project-overview PDF/Word documents.
- Excludes API keys, `.env` files, environments, browser binaries, downloaded
  documents, raw/processed datasets, model checkpoints, and temporary report
  renders and test runs. Existing files are preserved on disk.
- The existing historical-object scan examined 2,269 blobs and found zero matches
  for the checked Google/GitHub/OpenAI token signatures, AWS access-key IDs and
  private-key headers. This signature scan is a precaution, not a proof that all
  possible sensitive text is absent.
- No historical blob exceeds GitHub's 100 MiB regular-file limit. Existing
  historical report archives are retained in commit history.

## Runtime qualification

The existing local interface returned HTTP 200 at `http://127.0.0.1:7867/` and its
session API responded. That launched process has no external LLM key configured.
Authenticated live-source execution was not reverified for this publication.
The user must enter their private key through the normal launcher for complex
instructions.

A fresh checkout needs the retained runtime assets listed in
[`GITHUB_SETUP.md`](GITHUB_SETUP.md) and [`RUNTIME_ASSETS.json`](RUNTIME_ASSETS.json).
In particular, the BiLSTM loader checks the validation file's hash even when a
calibration cache exists. Interface startup alone does not establish that trained
inference is ready in a fresh clone. No new model-performance numbers, human
approvals, external download approvals or live-browser success claims are made.
