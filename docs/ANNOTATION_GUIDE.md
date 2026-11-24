# NeuroPilot annotation guide

The seven intent names and eight slot names are fixed in `configs/intent_schema.yaml`.
All 1,120 initial commands were generated from AI-authored controlled templates. They are **not human validated**.
The raw annotation file and template catalog are retained; source records are never silently relabelled as reviewed.

| Intent | Meaning | Boundary policy |
|---|---|---|
| OPEN_WEBSITE | Navigate to a site, URL, or visible result | A visible result uses TARGET, including “Open the first relevant search result.” |
| SEARCH | Search the web or named website for information | QUERY is the complete topic, excluding command words and final sentence punctuation. |
| FIND_DOCUMENT | Discover a paper, report, manual, or document | An exact title or filename uses FILE_NAME; a topic uses QUERY. No download is implied. |
| DOWNLOAD_FILE | Save an existing remote document locally | “Save the document in my Research folder” uses TARGET and DESTINATION; creating a new document is unsupported. |
| NAVIGATE_BACK | Return one browser-history entry | No slots; multiple-step history navigation is not included. |
| SCROLL | Move the page viewport | DIRECTION retains its surface form. AMOUNT includes the unit. Top/bottom imply an endpoint and omit AMOUNT. |
| OUT_OF_SCOPE | Unsupported or insufficiently specified request | No slots, including writing, translation, account login, purchases, uploads, shell actions, and “Fix it.” |

| Slot | Definition / allowed content |
|---|---|
| QUERY | Free text topic. Document-topic searches also use QUERY. |
| WEBSITE | Site name or bare hostname, e.g. GitHub or arxiv.org. |
| URL | Explicit scheme URL, or host with a path/query/fragment. |
| TARGET | A visible or selected contextual referent; no fabricated element IDs or coordinates. |
| FILE_NAME | Exact title or filename, excluding quotation marks. Titles need not have extensions. |
| DESTINATION | Folder name or local directory path, including a natural phrase such as “my Research folder.” |
| DIRECTION | up/down/left/right/top/bottom, case preserved. |
| AMOUNT | Number or number word plus unit, e.g. “500 pixels”, “two pages”, “one screen”. |

Offsets are zero-based Python Unicode character indices with exclusive ends. Include internal spaces;
exclude surrounding whitespace and command punctuation. Slots cannot overlap. Surface spelling is retained,
including deliberate typos. BIO uses deterministic `\w+|[^\w\s]` tokenization, with explicit token offsets.
URL punctuation and filename punctuation are separate tokens with aligned BIO tags. PAD=0 and UNK=1;
vocabulary fitting uses only the training split, with casefolded tokens. Review corrections must update spans.

There are 140 authored template groups. Slot-masked, punctuation-normalized constructions with similarity
at least 0.92 are joined into 136 groups before the seeded split. This is a conservative lexical heuristic,
not a guarantee of semantic independence. Grouped subset selection achieves 784/168/168 examples, with
112/24/24 per intent. All variants of a group stay together. Test commands remain provisional pending review.

## Language review

Use the Commands tab in the local review interface (test and validation first), or inspect `data/processed/nlp/annotated_source.jsonl`. Export actual reviewer decisions, or create a JSON array:

```json
[{"id":"np_00001","reviewer":"Your actual name","decision":"reviewed","record_sha256":"COPY_THE_CURRENT_SOURCE_FINGERPRINT_FROM_THE_REVIEW_EXPORT"}]
```

Corrections may include `text`, `intent`, and `slots`; `decision` may also be `rejected`.
Apply with `python scripts/review_commands.py --decisions path/to/decisions.json`, then
`python scripts/prepare_nlp.py`. History is preserved in an interim review file; raw generation remains unchanged.
Do not mark examples reviewed merely because structural tests pass. Audit class decisions, especially
visible-result navigation, contextual downloads, title-versus-topic searches, typos, and ambiguous commands.

## Visual classes and precedence

Exact IDs: 0 SEARCH_INPUT; 1 BUTTON; 2 LINK; 3 TAB; 4 MENU; 5 DOWNLOAD_CONTROL.
Definitions are in `configs/visual_classes.yaml`.
Precedence is DOWNLOAD_CONTROL > TAB > MENU > SEARCH_INPUT > BUTTON > LINK.
A download attribute is required for automatic DOWNLOAD_CONTROL proposals. A generic textbox is never
automatically a search input. TAB requires the page role `tab`, not browser chrome. MENU identifies the
trigger with `aria-haspopup="menu"`, not every item inside an expanded menu. Navigational menu items remain LINK.

DOM candidates must be enabled, visible, at least 4 CSS pixels on each side, at least 75% within the viewport,
and unobscured at seven of nine sampled points. Boxes are clipped to the visible viewport. Very small or
heavily clipped controls are omitted, so completeness still needs review. Device pixel ratio is 1 for custom
captures. The screenshot uses viewport coordinates and contains no browser chrome. Duplicate class/box proposals
are removed. Fixture expected-class attributes independently check semantic agreement at capture; this is
recorded as `fixture_verified`, never as a human review.

The original 360 controlled fixture views share one HTML source. **They are one training group.** External Python
documentation is a separate validation group, NumPy documentation is a separate test candidate group,
and pandas/Matplotlib documentation form additional training groups. External annotations are held for review;
there is no approved gold test set yet.
Keeping related templates together takes priority over manufacturing a 70/15/15 visual split.

Image review states are `needs_review`, `reviewed`, and `rejected`; annotation generation provenance is
`auto_generated`. Human corrections retain original proposals in review history. Verified fixtures may be
exported only as development training labels. Unreviewed external images and all unreviewed test labels are held.

## Visual review

```powershell
.\.venv\Scripts\python.exe scripts/review_annotations.py
.\.venv\Scripts\python.exe scripts/serve_review.py --port 8765
```

Open `http://127.0.0.1:8765/data/interim/annotation_review/index.html`.
Inspect every box, edit the JSON for corrections or missing boxes, enter the actual reviewer name, and
accept/reject each image. Download the decisions and apply:

```powershell
.\.venv\Scripts\python.exe scripts/review_annotations.py --decisions C:\path\visual-review-decisions.json
.\.venv\Scripts\python.exe scripts/prepare_yolo.py
```

The exporter archives a previous generated export under `data/interim/yolo_exports/` when review decisions,
labels, or selection change, then rebuilds the canonical export. This prevents rejected images remaining in
training and preserves earlier annotations. Untracked existing exports are refused. Do not delete raw screenshots.
Review the independent NumPy test candidate group before calling it a gold test set. Public WebUI records
remain separate from this dataset even after conversion.

The working interface also includes Commands and WebUI tabs, filters, direct box editing/drawing, draft recovery, and named decision export. See [the full QA workflow](QA_REVIEW_WORKFLOW.md). Twenty-four separate held-out challenge captures supplement the original NumPy test views; their shared template group remains test-only. Use `scripts/export_approved_datasets.py` for strictly approved training inputs.

## Phase 1 validation extension and approval receipts

Twelve original Orchid portal views are validation-only (`phase1_validation_orchid_v1`). They do not reuse the original training template or test challenge template. The candidate split is now 372/24/30; all original 414 assignments are unchanged. Candidate coverage is distinct from approved ground truth.

Production review imports require the source fingerprint supplied by the interface. A reviewer name or a manually changed `review_status` alone does not grant approval. The full decision receipt, fingerprint and prior annotation are retained, and later edits invalidate that approval. Automatic fixture exports are limited to development training images; validation/test exports require recorded reviewer approval.

The review dashboard distinguishes imported decisions, browser-only decisions and unaccepted editing drafts. Editing drafts can be saved/restored/exported without a reviewer name and never enter approved corpora. Alt+Left/Right navigates; no keyboard shortcut grants approval. Use the seven numbered priority buttons, including all 168 NLP test and 168 NLP validation examples first.

## S0 label tiers (2026-11-24)

The default training policy is now gold-test: train and validation may contain silver (provisional)
labels, with a loud banner and per-split counts. Gold still requires an actual recorded human approval.
A claimed tier alone never grants approval. Test evaluation requires every included record to be gold;
strict requires gold throughout. Original raw annotations and frozen groups remain unchanged.
See S0_REPORT.md for measured validation-only experiments and the empty natural-test template.
