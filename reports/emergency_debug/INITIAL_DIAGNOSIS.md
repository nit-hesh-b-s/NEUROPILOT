# Initial emergency diagnosis

Working repository: C:/Users/nithe/OneDrive/Documents/ChatGPT/NEUROPILOT-ANNDL, branch phase2-pragmatic.
Recovery checkpoint d414949 preserves the unfinished workflow extension; 1b41b7d parks it to comply with the emergency instruction not to add features. No original datasets or model weights were removed or changed.

## Confirmed failures

| Failure / severity | Reproduction | Component and cause | Evidence |
|---|---|---|---|
| Open context rejected / high | Starting URL is the local fixture; preview "Open the website." | planner.py OPEN_WEBSITE branch ignores the supplied current URL when TARGET is "the website". Actual model predicts OPEN_WEBSITE at 0.993807. | baseline_commands.json; failing regression |
| Article-style find loses query / high | "Find a document about neural networks." | Model accepts FIND_DOCUMENT but returns no slot. Existing literal argument parser omits "a/the", so it raises "What should I search for?" instead of preserving the explicit topic. | baseline_commands.json; failing regression |
| Invalid Kaggle hostname / medium | "Go to Kaggle" | Model correctly identifies OPEN_WEBSITE/Kaggle; known-site resolution lacks Kaggle, so plan URL is https://Kaggle. | baseline_commands.json; failing regression |
| Long dataset request rejected / scope limitation and poor feedback | Screenshot's request combines Kaggle navigation, dataset search and three downloads. | Actual model predicts OUT_OF_SCOPE at 0.999041. Existing schema only supports restricted browser actions/PDF download. It does not implement general dataset acquisition; generic "Unsupported intent" hides that limitation. It must not be reported as working or bypassed with fabricated predictions. | User failure trace; supplied screenshot |
| Search falsely passes without submission / high | Controlled form prevents submission while unrelated body text already mentions "graph algorithms". | executor.py search wait accepts a pre-existing query anywhere in body; the no-op action reports success. | Actual bundled-Chromium regression: expected timeout did not occur |
| Scroll state resets between commands / high | Scroll down, then scroll up in the UI. | Worker launches a fresh context each time; app/worker do not pass the previous viewport state. The next action starts at the top and can report boundary satisfaction without undoing the first scroll. | Failing state-restoration regression; baseline scroll traces |
| Wrong instance risk / high operational limitation | Expected port 8501 vs repository paths displayed in the app | 8501 serves a separate copied project under ANN-NEUROPILOT-ZIP. This workspace's original app runs on 8502. Do not stop the copied app or mix its worker files into evidence. | Process command lines; previous verified workspace guard |

## Existing behavior to verify, not assume

Navigation, ordinary search, PDF approval/cancel, back navigation, YOLO and voice already have implementation. Historical test totals are not accepted as current UI proof.
"Find a document about graph algorithms" may have no matching document in the current synthetic catalogue; do not invent a matching result to make that case pass.
No startup fatal error was present in the inspected original server log. Browser-worker exceptions and stale-control handling will be exercised before being called defects.

## Baseline tests

Six new emergency regressions failed before changes, including two controlled browser checks. Their assertions target existing functions; they do not grant any new dataset-download capability.
The raw model output and weights will remain unchanged. Fixes must preserve strict unsupported-command rejection and expose the actual limits.

Additional reproduced defect: FIND_DOCUMENT accepted an unrelated Attention Is All You Need result for a graph algorithms query. A controlled browser test failed with DID NOT RAISE. The search action needs a matching candidate before claiming document discovery. This is separate from simply submitting a search.
Additional confirmed grounding defect: a lone Username text field was selected for a search request despite no search semantics. A controlled Chromium regression failed before the guard. Search must require search type/role/name/label evidence in both DOM and visual-assisted candidates.
Timing defect: rejected UI previews stored a hardcoded elapsed_seconds=0. This has been replaced by measured preparation time; the Chrome refusal check will assert nonzero timing.

Additional public-site reproduction: Wikipedia displayed an exact Graph algorithms link in .mw-search-exists, but the FIND_DOCUMENT candidate and open-result selectors omitted that container. The first public Chrome check failed with clarification_required. A new controlled browser test reproduced the selector omission before correction. The final public Chrome rerun passes after including that existing result container.

Test harness findings: the legacy UI smoke script picked up a concurrent session result from the shared worker folder, and did not cancel a pending PDF before preparing its next instruction. The harness now filters its expected command and operates the existing cancellation button. A Windows default-temp-folder permission failure was avoided using a fresh workspace-local pytest basetemp; it was not an application defect.
