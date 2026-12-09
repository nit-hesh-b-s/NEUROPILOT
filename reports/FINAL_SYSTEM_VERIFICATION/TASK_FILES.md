# Task files and artifact locations

Verified source commit: `bde52ef` on `codex/final-complex-verification-20261209`.

## Source and verification tools in the source commit

- `scripts/build_complex_acceptance_reports.py`
- `scripts/final_gradio_verification.py`
- `scripts/final_system_ui_checks.py`
- `scripts/replay_acceptance_decisions.py`
- `scripts/run_agent_command.py`
- `scripts/run_complex_acceptance.py`
- `scripts/start_llm.py`
- `scripts/verify_acceptance_fixtures.py`
- `scripts/verify_acceptance_isolation.py`
- `scripts/verify_acceptance_voice.py`
- `scripts/verify_final_stop.py`
- `src/neuropilot/agent/browser_sequence.py`
- `src/neuropilot/agent/collection_workflow.py`
- `src/neuropilot/agent/console.py`
- `src/neuropilot/agent/discovery_runner.py`
- `src/neuropilot/agent/discovery_sources.py`
- `src/neuropilot/agent/executor.py`
- `src/neuropilot/agent/file_downloads.py`
- `src/neuropilot/agent/gemini_interpreter.py`
- `src/neuropilot/agent/goal_parser.py`
- `src/neuropilot/agent/planner.py`
- `src/neuropilot/agent/presentation.py`
- `src/neuropilot/agent/research_planner.py`
- `src/neuropilot/agent/research_runner.py`
- `src/neuropilot/agent/research_sources/arxiv_source.py`
- `tests/test_final_system_repairs.py`
- `tests/test_gemini_interpreter.py`
- `tests/test_research_parser.py`

The report update also adds `scripts/serve_acceptance_reasoning_fixture.py`, test-only assets under `fixtures/agent_demo/final_verification/`, and the evidence/report package in this directory. The model and dataset snapshot is checked in `preservation_final.json`.

Unrelated prior frontend, manuals and other workspace edits were preserved and were not staged with the source-fix commit.

## Reports

- `COMPLEX_TEST_RESULTS.md`: exact 35 cases and execution scope.
- `PASSED_COMPLEX_TASKS.md`: PASS cases only.
- `FAILED_PARTIAL_BLOCKED_TASKS.md`: unresolved operations and blockers.
- `DEFECTS_FIXED.md`: root causes and retest scopes.
- `complex_task_results.json` and `.csv`: machine-readable outcomes.
- `FINAL_RELEASE_ASSESSMENT.md`: counts, regression results and startup commands.
- `evidence/`: genuine screenshots/traces and retained-byte manifest.
- `source_checkpoint_before_fixes.zip`: original source checkpoint.