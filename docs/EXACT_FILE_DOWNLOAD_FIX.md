# Exact source-file downloads and screenshot removal

The screenshot panel was removed from the Gradio dashboard; internal screenshots used by browser traces/YOLO were preserved.

The user's saved collection b7c8611561694a4b9fcdbb25cd319c47 already contained three verified Kaggle ZIP archives corresponding to the three selected datasets. The UI offered only results.csv, files.csv, state.json and trace.jsonl as downloadable links, so users could download reports but not the source archives.

Changes:
- Separate Downloaded source files — datasets and documents from Reports only — CSV, JSON and execution trace.
- Serve only approved, verified, existing files under the approved root; check stored SHA-256 when available.
- Bind each proposed file to a displayed selected result, show result number/title next to filename/URL/destination, and include binding in new CSV exports.
- Do not substitute files from extra inspected/unselected results or silently change a selected Hugging Face dataset.
- Legacy files without a matching displayed result cannot be offered for approval or as source downloads.
- Preserve all raw datasets, existing downloads, split assignments, approvals and model checkpoints.

## Real Chrome verification

On the updated local console at port 7864, loaded the exact saved collection from the screenshot. Confirmed zero Actual browser screenshot panels. Clicked each of the three real ZIP download links in Chrome and saved a test copy. All three browser copies match the recorded approved-file SHA-256 values and pass ZIP CRC validation. No external redownload or extraction was performed.

- Twitter Sentiment Analysis: 9eafb93f23cd_Twitter_Sentiment_Analysis.zip — 2,090,169 bytes; SHA-256 4bed1a1d89176b5d75abd1ff68f4199db0718640f95b6096624c2179af1dc58a. Archive entries: twitter_training.csv, twitter_validation.csv.
- Sentiment Analysis: 2f682d1e8878_Sentiment_Analysis.zip — 14,603 bytes; SHA-256 a1246ab5f53cffa6a0bba7e89157e4db325743aa880ec85ee3ec5d075000a51d. Archive entries: sentiment_analysis.csv.
- Financial Sentiment Analysis: 11ade3a2d6ef_Financial_Sentiment_Analysis.zip — 282,375 bytes; SHA-256 51ad14ce0b58f642f475e4aae7f04595125431fd16b2b5de7db8161ffe368b3f. Archive entries: data.csv.


Evidence: artifacts/exact_file_verification/results.json and source_files_ui.png; tracked copy reports/autonomy/exact_file_browser_evidence.json.

Tests: 27 passed in 16.72 seconds (reports/autonomy/exact_files_release.xml). The immediately preceding run had a misplaced assertion in the new test; it was corrected and rerun. Earlier XML is retained. No successful external source acquisition is inferred from unit inputs.

## Use

After restarting the Gemini console, open http://127.0.0.1:7861/?__theme=dark .
The already tested updated UI is also at http://127.0.0.1:7864/?__theme=dark (no Gemini key in that process).

To recover these already approved files, expand Resume a saved collection and load:
b7c8611561694a4b9fcdbb25cd319c47

Click the ZIP links under Downloaded source files — datasets and documents. Reports are a separate section. The Kaggle datasets are supplied as ZIP archives containing the listed CSV files; no fake standalone CSV URL was generated.

Restart command from the project folder:
    .\.venv-gemini\Scripts\python.exe scripts/start_gemini.py --frontend console --port 7861

The user must enter the private key at the hidden prompt. A running Python UI needs this restart to load changed components; Codex does not inspect or extract the key.

## Verified primary console after restart

The user restarted port 7861 with their key. Actual Chrome verification confirmed the screenshot panel is absent, all three correct source ZIP links are present, and a download from the primary console matches the approved source SHA-256. Evidence: artifacts/exact_file_verification/primary_results.json and primary_console.png. No further restart is required for these fixes.
