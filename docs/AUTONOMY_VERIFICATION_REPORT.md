# NeuroPilot autonomy and Chrome verification — 2026-12-01

Overall: **PARTIAL with live core workflows verified.** After the user restarted the key-bearing console, real Gemini/Chrome research, dataset, GitHub, documentation, mixed-source, conversational and five alternate-phrasing tests completed their read-only stages. Requested downloads stop at exact approval; no new approvals were invented. Physical microphone testing was explicitly skipped, and a missed visual target remains recorded.

## Implemented behavior

- One **Run instruction** submits, interprets, validates and executes routine browser work automatically. No mandatory preview click or Starting URL field.
- Separate candidate/selection counts preserve “find five, select three.”
- Up to four bounded resource workflows compose existing arXiv/discovery workers; a failed source does not discard successful siblings.
- One batch approval binds the complete exact selected URL/destination/size snapshots before any download. All targets validated before I/O, receipts saved, retries stay in scope, duplicate batch replay does not redownload.
- Existing download validators and safe folders retained; no downloaded files executed or extracted.
- Browser cookies/local storage persist in a dedicated private console-session folder. URL history and scroll state restore between workers. Browsers relaunch between workers; this is not an indefinitely live tab or restoration of every dynamic page/form state. Stored cookies are not exported in reports.
- DOM/accessibility remains primary. YOLO requires actionable hit-test targets, deduplicates equivalent link targets and refuses ambiguity. Navigation now waits for actual URL changes.
- Task summary, real progress events, wrapped source/metadata table, exact download table, final summary and CSV/JSON/trace downloads are primary. Technical JSON/logs are collapsed.
- Missing Gemini credentials permit only existing validated BiLSTM/browser commands as an explicitly labelled fallback; complex requests show a configuration error instead of fake interpretation.
- Source fixes include RNN aliases, disclosed Hugging Face/Kaggle fallback, source filename preservation, and following observed official documentation download indexes. Documentation bundles are labelled as broader than the requested module.
- Incomplete downloads and candidate shortfalls cannot receive SUCCESS.

## All 12 scenarios

The scenario status covers the full requested scenario, not only its backend. Current PARTIAL outcomes retain pending file approvals or physical-microphone/visual/failure-coverage limits; core live Gemini interpretation has now been exercised.

| # | Scenario | Status | Actual evidence / remaining limit |
|---:|---|---|---|
| 1 | Research collection | PARTIAL | Live Gemini preserved pool 5/select 3; three abstracts verified. New targets await approval; earlier separately approved three-PDF batch remains verified. |
| 2 | Dataset collection | PARTIAL | Live Gemini: three datasets and three verified pages, one exact file awaiting approval. No unapproved dataset download. |
| 3 | GitHub discovery | PASS | Live Gemini: five repositories inspected/compared, three selected with actual README links and stars; browser status SUCCESS. |
| 4 | Documentation | PASS | Live Gemini plus literal worker guard: five official pages verified and genuine full documentation bundles identified. Identification-only status SUCCESS, no unnecessary download decision. |
| 5 | Multiple-source collection | PASS | Live Gemini: five papers plus five datasets, ten verified pages; combined reports exported. |
| 6 | Conversational mixed goal | PARTIAL | Live Gemini: three recent papers plus three datasets, six verified pages; four exact candidates await approval as requested. |
| 7 | Five phrasings | PASS | Five real Gemini requests and live browser executions succeeded; all preserved two recent transformer-architecture papers, abstracts, report and no downloads. Automated constraint checks, not a human-reviewed evaluation dataset. |
| 8 | No starting URL | PASS | All live tests entered only natural-language instructions; sources selected automatically without a Starting URL field. |
| 9 | One batch approval | PASS | Earlier real user-approved external batch: three verified PDFs, one receipt. Actual Gradio synthetic batch and replay checks retained; new targets not auto-approved. |
| 10 | Voice | PARTIAL | Existing synthetic recording/transcription/Chrome test passed. Physical-microphone check explicitly skipped by user. |
| 11 | YOLO grounding | PARTIAL | Recorded original-detector link click passed hit-test and exact URL checks; missed Runners target retained, no broad detection improvement claimed. |
| 12 | Failure recovery | PARTIAL | Live rendering failure reproduced/fixed/retested. Blocked-source fallback and bounded connection failures recorded; provider-invalid-response cases are controlled unit tests, not a live provider outage. |

## Actual approved external PDFs

Approval provenance is the user's explicit chat approval of this exact three-file batch, not a fabricated UI/human-review receipt. One batch receipt covers all three files. Collection:
artifacts/collections/595564c031034e21b2304d2ef6ac06dd/state.json

- MSA-DCNN: A Data-Efficient Multi-Scale Attention Deformable CNN for Medical Image Classification
  - URL: https://arxiv.org/pdf/2607.06083v2
  - Saved: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads\research\a5dc8d4c267e46cdbec53c8935e943bb\2607.06083v2.pdf
  - 675,044 bytes; 11 pages; valid PDF. SHA-256: 4db9a5e68f0910b950edc3c522cf4c99f9a84b751e1ad54228be7466a0d401fe.
- A Lightweight CNN Integrated Compact Convolutional Transformer for Multi-Scale Feature Learning and reducing computational complexity for breast cancer mammography image detection and classification
  - URL: https://arxiv.org/pdf/2609.18212v1
  - Saved: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads\research\a5dc8d4c267e46cdbec53c8935e943bb\2609.18212v1.pdf
  - 3,610,584 bytes; 56 pages; valid PDF. SHA-256: d886b456cb27ea90a916279c124c453bf2b9b7b54b054f98ca0797021dc111bc.
- Deep neural networks with Fisher vector encoding for medical image classification
  - URL: https://arxiv.org/pdf/2605.01667v1
  - Saved: C:\Users\nithe\OneDrive\Documents\ChatGPT\NEUROPILOT-ANNDL\artifacts\downloads\research\a5dc8d4c267e46cdbec53c8935e943bb\2605.01667v1.pdf
  - 2,106,240 bytes; 28 pages; valid PDF. SHA-256: 2bea878b43b4bcc4508bafc58b87a24ed869e74c5313c262160b69a229431fbe.

## Test and Chrome evidence

- targeted_fixed.xml: 56 tests; 0 failures; 0 errors; 25.950 seconds.
- regression.xml: 76 tests; 0 failures; 0 errors; 11.400 seconds.
- final_targeted.xml: 66 tests; 0 failures; 0 errors; 23.161 seconds.
- release.xml: 56 tests; 0 failures; 0 errors; 15.328 seconds.
- browser_release.xml: 38 tests; 0 failures; 0 errors; 14.399 seconds.
- final_checks.xml: 19 tests; 0 failures; 0 errors; 3.189 seconds.
- status_checks.xml: 30 tests; 0 failures; 0 errors; 12.454 seconds.

- docformat_checks.xml: 19 tests; 0 failures; 0 errors; 12.579 seconds.
- schema_checks.xml: 33 tests; 0 failures; 0 errors; 5.457 seconds.

Suites overlap; counts must not be added. Only targeted suites were run; no repeated full-suite claim. Initial new-test import failure, Windows temporary-folder permission errors, inspection-budget regression, initial UI batch finalization failure and the simple-command missing-action-field bug are retained in logs/earlier XML. The UI retry passed after state/export handling and request handling fixes. The first batch finalization failure's exact exception was not captured, so no conclusive root cause is claimed; later workers now save diagnostic logs.

Actual installed Chrome: 158.0.8127.37. Main dashboard evidence:
artifacts/autonomy/dashboard/be00db7a6816/results.json and PNGs.
This dashboard test includes explicitly fictional local paper fixtures and explicitly synthetic audio; those are not real research records or physical microphone evidence.

Real source evidence:
- artifacts/autonomy/live_sources/11f154478025/ — medical papers, sentiments, GitHub and initial docs
- artifacts/autonomy/live_sources/886bbf020d10/ — mixed collection, general search fallback, Kaggle and initial RNN shortfall
- artifacts/autonomy/live_sources/ed1d1b3d5e51/ — corrected documentation discovery
- artifacts/autonomy/live_sources/a6f041be6d89/ — corrected RNN dataset discovery
- artifacts/autonomy/paraphrases/d4d5512e4c2d/ — five deterministic variants, actual live paper/browser runs
- artifacts/autonomy/browser/6b964198b61f/ — successful visual link grounding, overlay, URL check, cookie/storage check and actual refused localhost connection
- artifacts/autonomy/browser/1d4a366b5947/ — missed/ambiguous visual target retained

Source checks use explicitly labelled test-authored schema inputs, not mock outputs presented as Gemini predictions. CSV/JSON reports contain actual acquired results. No paid services, new training data, model retraining or Qwen integration occurred. Existing checkpoints are preserved.

## Permission sources

- NeuroPilot: read-only steps no longer require individual confirmation; file decisions are one exact-target batch.
- Chrome: physical microphone permission remains a real browser authorization. Website authentication and CAPTCHA are not bypassed.
- Websites/APIs: denied pages, missing files, rate limits and fallback sources are reported. Kaggle metadata/archive candidates were found, but its HTML pages were not verified in the recorded check; no archive approval or download is claimed.
- Codex: development sandbox/network/process authorizations are tool controls, separate from NeuroPilot. They were not removed or bypassed.

The current data validators check formats, signatures/parsers, bounded archives and transfer completeness. CSV/text are sampled; Parquet uses header/footer checks; legacy DOC checks the OLE container signature. These are not full scientific data-quality, malware, or every-record integrity audits. No annotations were marked human-reviewed.

## Startup

The current authenticated application is running at:
http://127.0.0.1:7861/?__theme=dark

This process passed the live Gemini/Chrome tests after the user entered the key privately. The earlier no-key development dashboard at port 7863 is separate.

From the EXISTING project folder, start the primary Gemini console:

    .\.venv-gemini\Scripts\python.exe scripts/start_gemini.py --frontend console --port 7861

Enter the key at the hidden terminal prompt, never in chat or an instruction. Open:
http://127.0.0.1:7861/?__theme=dark

The launcher now defaults to console/7861. The old interface remains available explicitly:

    .\.venv-gemini\Scripts\python.exe scripts/start_gemini.py --frontend streamlit --port 8503

Use Run instruction. Browse/inspect/rank/report steps run automatically. If files are pending, review the exact table, select the files, then Approve selected batch once. Changed targets require a new decision. Stop cannot undo finished actions/saved files.

To revisit actual approved research, expand Resume a saved collection and load:
595564c031034e21b2304d2ef6ac06dd

Next steps: approve only desired exact file batches in the running application; keep the missed visual target as a detector limitation. The user explicitly skipped physical-microphone testing. New unapproved dataset/PDF/archive targets remain pending; identification-only documentation bundles require no approval until a download is actually requested.


## Final running-app check

The final process at port 7863 returned the dashboard in actual Chrome; no Starting URL was present, the missing-Gemini-key banner was visible, the real approved collection loaded as SUCCESS, and a newly submitted Open Wikipedia command completed successfully. Evidence: artifacts/autonomy/final_ui/results.json and PNGs.

Recoverable starting checkpoint was 7b080f7. README, secure launcher, console, bounded workers, schema/compiler, grounding, state/presentation helpers, targeted tests and three verification scripts were updated. Full changed-file and artifact evidence is in reports/autonomy/evidence.json. No checkpoint bytes changed: original hashes match the preserved baseline.


## Live Gemini continuation — 2026-12-01

Port 7861 authenticated successfully without exposing or extracting its key. Actual Gemini interpreted:
“Find five recent research papers about CNN-based medical image classification, select the three most relevant, open their abstracts, and download their PDFs after approval.”
It preserved candidate count 5 and selection count 3; the browser verified 3 abstracts and presented 3 pending exact PDF targets. No new download approval was assumed.

Evidence: artifacts/autonomy/live_gemini/2105875f77a3/results.json and screenshots.
The next combined request and a dataset request hit a real UI renderer error, not a claimed successful execution. Discovery worker plans use human-readable strings in steps; the summary treated every step as a dict and crashed again while trying to render the error. The fix checks the step type and clears the failing prepared plan on the error path. Regression test covers both discovery and combined summaries. 20 targeted tests passed in 12.97 seconds (reports/autonomy/live_summary_fix.xml).

The failed scenarios require a restart of the user's existing key-bearing terminal to load this code. No app process was inspected for its key, and no restart with an invented/inherited credential was performed. Live failure logs remain preserved; previous deterministic/source-component passes are not substituted for live Gemini results.


## Successful authenticated continuation after restart

The renderer fix was loaded by the user's restart. Actual latest live runs:
- artifacts/autonomy/live_gemini/bfdac119880f/results.json — main live acceptance run.
- artifacts/autonomy/live_gemini/0457979a4262/results.json — corrected documentation workflow.

All five real Gemini phrasings returned SUCCESS, selected two papers, opened two abstracts and performed zero downloads; automatic field checks passed for topic/count/date/abstract/no-download constraints.

Documentation initially returned PARTIAL_SUCCESS because Gemini assumed a PDF-only filter and download quantity the user had not supplied. The authoritative worker now checks literal identification-only intent, preserves explicitly requested formats, discovers supported formats when none are requested, and shows candidates without asking for download approval. Raw Gemini decisions remain recorded alongside a visible normalization note. A targeted regression suite passed 11 tests in 13.12 seconds; this live documentation retry returned SUCCESS with five verified pages. The worker fix loads on each new task without another key-bearing console restart.

Physical microphone verification was explicitly skipped by the user. Synthetic voice success is retained as synthetic only. All prior failures and pending-file states remain in evidence; none were replaced with fabricated completions.

Final continuation regression: **57 passed, 0 failures/errors, 19.37 seconds**, in reports/autonomy/live_final_regression.xml. Suites overlap; no full-suite total is inferred. The authenticated primary app at port 7861 returned HTTP 200 after these checks.
