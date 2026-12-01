# NeuroPilot autonomy and Chrome verification — 2026-12-01

Overall: **PARTIAL.** The key-bearing console is now running and a real Gemini research instruction passed. Live testing exposed a dataset/combined-plan summary-rendering bug; the minimal fix passed 20 targeted tests, but the key-bearing process must restart before its live retest. Physical microphone and the recorded visual-target miss remain unresolved.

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

The scenario status covers the full requested scenario, not only its backend. “PARTIAL” often means the browser component passed but Gemini or a user-dependent stage remains unverified.

| # | Scenario | Status | Actual evidence / remaining limit |
|---:|---|---|---|
| 1 | Research collection | PARTIAL | Browser/download component PASS: requested candidate pool 5, selected 3, verified 3 abstracts and 3 PDFs after ONE real user batch approval. Gemini interpretation not executed this turn. |
| 2 | Dataset collection | PARTIAL | 3 real sentiment datasets, 3 verified pages, one exact file prepared. New destination has no approval; no new CSV downloaded. |
| 3 | GitHub discovery | PARTIAL | Browser component PASS: pool of 5 inspected/compared, 3 selected with real README links and stars. Gemini interpretation pending. |
| 4 | Documentation | PARTIAL | Browser component PASS: 3 official asyncio pages verified; real full documentation ZIP located via observed download-index link. No topic-specific standalone PDF claimed; no download approved. |
| 5 | Multiple-source collection | PARTIAL | Browser component PASS: 3 real arXiv papers plus 3 real public datasets; 6 pages verified and combined CSV/JSON exported. Gemini interpretation pending. |
| 6 | Conversational mixed goal | PARTIAL | Backend retry PASS: RNN synonym matching returns 3 papers plus 3 datasets; 6 pages verified and 4 exact download candidates remain pending. No live conversational Gemini request. |
| 7 | Five phrasings | PARTIAL | 5 actual deterministic parser variants executed against live arXiv with 2 verified abstract pages each. This is not Gemini phrasing evaluation. |
| 8 | No starting URL | PASS | No Starting URL control. Automatic adapters selected from validated source=auto goals; ordinary UI command automatically opened Wikipedia. Live Gemini path still requires key. |
| 9 | One batch approval | PASS | User chat approved 3 exact external PDF targets once; 3 verified, one receipt. Actual Gradio synthetic fixture batch also verified 3 files with one click; replay test prevents repeat downloads. |
| 10 | Voice | PARTIAL | Synthetic WAV -> local transcript Open Wikipedia. -> one Run instruction -> actual Chrome navigation -> successful follow-up scroll. Physical microphone not tested. |
| 11 | YOLO grounding | PARTIAL | Original model produced 61 detections on live official documentation; one link click passed visual point/DOM target and exact URL checks. Runners target was not grounded and was refused; no detector retraining or broad accuracy claim. |
| 12 | Failure recovery | PARTIAL | Actual Bing failure fell back to GitHub with disclosure; unavailable localhost navigation stopped after 2 retries. Actual fixture corrupt/missing PDF and insufficient results tested. Invalid Gemini/HTTP error tests are controlled unit inputs, not a live provider outage. |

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

The inspected working dashboard is running at:
http://127.0.0.1:7863/?__theme=dark

It currently has no Gemini key: simple trained browser commands, saved collections and batch controls work; complex live Gemini interpretation needs the secure launcher.

From the EXISTING project folder, start the primary Gemini console:

    .\.venv-gemini\Scripts\python.exe scripts/start_gemini.py --frontend console --port 7861

Enter the key at the hidden terminal prompt, never in chat or an instruction. Open:
http://127.0.0.1:7861/?__theme=dark

The launcher now defaults to console/7861. The old interface remains available explicitly:

    .\.venv-gemini\Scripts\python.exe scripts/start_gemini.py --frontend streamlit --port 8503

Use Run instruction. Browse/inspect/rank/report steps run automatically. If files are pending, review the exact table, select the files, then Approve selected batch once. Changed targets require a new decision. Stop cannot undo finished actions/saved files.

To revisit actual approved research, expand Resume a saved collection and load:
595564c031034e21b2304d2ef6ac06dd

Next acceptance steps: start 7861 with the intended key; run scenarios 1–7 through real Gemini and the final console; test a physical microphone; keep the missed visual target as a detector limitation rather than silently clicking a different control. Unapproved dataset/document/archive files remain pending.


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
