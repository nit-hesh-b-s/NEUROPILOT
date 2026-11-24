# WebUI preprocessing

Status: PARTIAL. Acquisition/conversion succeeded; mapped labels require review and remain outside gold YOLO.
Source: [biglab/webui-7k-elements](https://huggingface.co/datasets/biglab/webui-7k-elements), revision `9074021bf56a046dce359daf0e5d5dd85e5a033d`.
Official [copyright terms](https://github.com/js0nwu/webui/blob/main/COPYRIGHT.txt) were explicitly accepted
by the user in this session before payload download. This is not an unrestricted public-domain dataset.

Selected images: **300**; source rows inspected: **1871**.
Converted provisional boxes: **2837**; ambiguous/invalid source elements in the review queue: **6572**.
Non-actionable source elements ignored: **17611**.
Duplicate mapped boxes removed: **14**.
Similar image candidates skipped: **8**.
All 2837 mapped boxes also require review; the review queue count is additional, not an approval count.

| Source roles / meaning | NeuroPilot mapping | Policy |
|---|---|---|
| searchbox | SEARCH_INPUT (0) | Search-specific role only; generic textbox is ambiguous |
| button | BUTTON (1) | Provisional; no file-download semantics inferred |
| link, including inherited link roles | LINK (2) | No generic link-to-download mapping |
| tab | TAB (3) | Supported by converter; none observed in current mapped subset |
| menu / menuitem | no automatic MENU mapping | Container/item roles do not prove a menu trigger |
| download semantics | no automatic DOWNLOAD_CONTROL mapping | Released roles do not establish file intent |
| StaticText, LineBreak, image without action role, structural nodes | ignored | Non-actionable; raw source retained |
| textbox, unknown or ambiguous roles | manual queue | No invented class |

Actual mapped classes:

| Class | Boxes |
|---|---:|
| LINK | 2,693 |
| BUTTON | 122 |
| SEARCH_INPUT | 22 |

Schema: `image` contains embedded bytes/path; `labels` is a list of role-label lists. `contentBoxes`,
`paddingBoxes`, `borderBoxes`, `marginBoxes` are parallel lists of pixel xyxy boxes from the DOM box model.
`key_name` identifies the capture profile. The official source conversion code explicitly selects the first
and third box-model corners as `[x1,y1,x2,y2]`. Border boxes are appropriate control extents, but source
captures can have imperfect/misaligned geometry. Visual inspection of a real overlay revealed such risks
around image links. These boxes are proposals, never verified ground truth.

The HF card explicitly requires profile-dependent coordinate multipliers. The linked official
[dataset loader](https://github.com/js0nwu/webui/blob/a66277390db23f9c8baaa21d8189ab499339db7c/models/screenrecognition/ui_datasets.py#L24)
sets default=1, iPad-Mini/iPad-Pro=2, and iPhone-13 Pro/iPhone-SE=3. The selected default desktop records
therefore use multiplier **1**, confirmed against that code. The converter preserves the multiplier and
original CSS geometry, rejects unknown profiles, and has an independent tablet-scale unit test. No image-size
ratio is guessed. Mobile/tablet records are not part of the selected data.

Conversion divides scaled center/size by actual decoded image dimensions. NaN, zero-area, negative, and
out-of-image boxes are rejected rather than clipped or silently repaired. Original role labels and pixel
geometry, source row index, key_name, source filename/revision, and annotation provenance are preserved.
Duplicate class/geometry boxes retain additional source indices. Preview overlays cover the first 12 selected images.

The selection uses one desktop profile (`default_1280-720`) and unique pixel content with pHash distance >4
between retained examples. It is more diverse than selecting four device views per source page, but page/domain
identity is absent from this released subset. **300 records does not establish 300 unique sites.** No reliable
site-group train/test split can be produced from these fields alone, so WebUI is not merged into custom splits.

Outputs: `data/processed/webui/images/`, `annotations.jsonl`, `mapping_review.jsonl`, and `preview/`.
All records remain `needs_review`. Raw Parquet is immutable. The initial multi-viewport selection is preserved
in `data/interim/webui_selection_v1/` and is excluded from current selected-record counts.

Reproduce: `python scripts/download_webui.py --accept-webui-terms --limit 300` after reading the terms.
With the raw shard and source snapshots present, it runs offline without transferring the shard again.
Use overlays and retained original annotations for review before establishing a mapping gold standard.
