# Final release assessment

**Release: CONDITIONAL**

Supplied cases: 35. Executed/procedurally exercised: 35. Counts: PASS 28, PARTIAL 3, FAIL 0, BLOCKED 2, EXPECTED_REFUSAL 2, NOT_RUN 0.

Fresh-live, controlled fixture, recorded-response replay and transport simulation scopes are listed for every case in [the complete report](COMPLEX_TEST_RESULTS.md). They are not combined into a success percentage.

The current key-bearing console requires a restart to load the final two compiler corrections. They were verified using genuine recorded responses and actual Chrome workers; fresh live promotion is not claimed. Some provider calls returned HTTP 503. Physical microphone remains unverified.

## Execution modes

| Scope | Cases |
|---|---|
| Fresh live interpretation through actual Chrome Gradio UI; browser actions only where permitted | 21 |
| Recorded real provider response replay through corrected compiler and actual Chrome workers; NOT fresh live interpretation | 4 |
| Validated deterministic explicit-URL/section grammar in actual Chrome through configured Gradio app; no LLM interpretation claimed | 1 |
| Local fixture procedure using actual application components; no fresh LLM interpretation | 5 |
| Local fixture: real Gradio Stop during slow browser search and actual recovery command | 1 |
| Actual Chrome with two independent Gradio sessions, deterministic/trained fallback; no live LLM | 1 |
| Synthetic audio upload/transcription plus fresh live LLM and Chrome supplement; physical microphone not executed | 1 |
| Controlled loopback HTTP reasoning-service fixture through actual Chrome Gradio UI; no real key and no external provider call | 1 |

## Automated verification

- [release_12.xml](release_12.xml): 337 tests, 0 failures, 0 errors, 0 skipped; 87.529 seconds.
- [acceptance_release_15.xml](acceptance_release_15.xml): 341 tests, 0 failures, 0 errors, 0 skipped; 110.570 seconds.
- [acceptance_final_18.xml](acceptance_final_18.xml): 343 tests, 0 failures, 0 errors, 0 skipped; 93.153 seconds.
- [module_final_19.xml](module_final_19.xml): 65 tests, 0 failures, 0 errors, 0 skipped; 18.586 seconds.
- [final_build_20.xml](final_build_20.xml): 344 tests, 0 failures, 0 errors, 0 skipped; 100.765 seconds.

One synthetic YOLO training experiment was explicitly deselected. No model retraining was performed. The full-suite log records the one Starlette/AnyIO deprecation warning. Earlier environment and intermediate test failures remain available; overlapping runs are not pooled.

## Browser, safety and downloads

- Actual installed Chrome was used for the live and browser-fixture cases. Headless operation is stated in worker provenance.
- Slow-search Stop terminated all recorded owned processes; the next task succeeded. Two separate Gradio sessions retained distinct topics and disabled unrelated approvals.
- Saved verified files and CSV/JSON exports were served by Gradio; source hashes and modification times remained unchanged during restore.
- Corrupt PDF and ZIP traversal fixtures were rejected. No archive was extracted. Authorization/target mismatch and idempotency checks use controlled fixtures.
- Physical-microphone execution and abrupt cancellation during an active approved file transfer are not established by these checks.
- Exact T13/T14 transfer outcomes are in `acceptance_download_verification.json` when approved; no historical approval is applied to those new targets.
- The earlier separately approved three-PDF batch is supplemental evidence in `external_batch_verification.json`; it is not counted as T13 execution.
- Five independent reinforcement-learning paraphrases retained equivalent actual core constraints: [recorded comparison](paraphrase_equivalence.json). Live result sets were not forced to be identical.

## Preservation and Git

All 16 artifacts in the existing model/dataset/report hash snapshot remain unchanged: [preservation evidence](preservation_final.json). This is a bounded snapshot check, not a claim of hashing every raw file.

Git revision at report generation: `c6c0c38cfa0a2d45156ea4e36e0e6f2cd0c6bc58`. Recoverable source checkpoint: `source_checkpoint_before_fixes.zip`. Task-modified existing files are listed in `changed_from_checkpoint.json`; unrelated workspace changes were preserved.

Root causes, corrections and verification scopes are recorded in [the defect log](DEFECTS_FIXED.md). Original failure attempts remain in the complete report and phase JSON/XML files.

## Start the final build

Stop the old 7861 terminal with Ctrl+C, then run in PowerShell:

```powershell
cd "C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL"
.\.venv-gemini\Scripts\python.exe scripts/start_llm.py --frontend console --port 7861
```

Enter the API key only at the private terminal prompt. Open [NeuroPilot](http://127.0.0.1:7861/). Routine search/inspection runs automatically; only approve displayed exact file targets you intend to save.

No claim of universal correctness or independent human semantic review is made.