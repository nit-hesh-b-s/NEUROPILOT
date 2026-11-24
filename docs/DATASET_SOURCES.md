# Dataset sources and acquisition

Inspected official documentation and repository metadata on 12 November 2026. Snapshot generated 2026-11-12T11:26:53.939427+00:00.
Raw downloads are local research copies. Preserve attribution and upstream restrictions; no data is committed to Git.

| Dataset / publisher | Official source / repository | Revision | Terms | Splits | Published size | Strategy / actual status | Conversion / limitations |
|---|---|---|---|---|---|---|---|
| Custom commands / NeuroPilot workspace | Local authored templates | seed 20261112 | Original generated project data; no human validation claimed | train/val/test | 1120 commands | Generated locally; PARTIAL pending review | Character spans to deterministic BIO; 136 clustered groups |
| Custom screenshots / NeuroPilot + public documentation projects | Local fixture; four allowlisted documentation websites | Capture timestamps and fixture SHA in metadata | Original fixture; external PSF/BSD/Matplotlib documentation terms | Related site/template groups isolated; external labels held | 426 images | Captured locally; PARTIAL | DOM proposals; only fixture development labels exported |
| Mind2Web / OSU NLP Group | [HF osunlp/Mind2Web](https://huggingface.co/datasets/osunlp/Mind2Web), [official code](https://github.com/OSU-NLP-Group/Mind2Web) | `17ece8eb89862368edc0cc806acee6fca5163474`; conversion `9ff9f33b028fc6c4ec1d64678bed7f38b91f9a73` | CC BY 4.0 dataset; MIT code. Research-purpose release; do not redistribute unzipped evaluation data | train 1009; official test_task 252, test_website 177, test_domain 912 | Original train JSON ~6.03 GB; selected compressed files 853,670,311 bytes (0.854 GB) | Public, not gated; pinned HF conversion shards; COMPLETE for all official training metadata | Preserve IDs, operation order, positive target metadata. HTML and negative candidates omitted from processed output. Evaluation ZIP deliberately not acquired |
| WebUI element subset / BIG Lab, CMU | [biglab/webui-7k-elements](https://huggingface.co/datasets/biglab/webui-7k-elements), [official project](https://github.com/js0nwu/webui) | `9074021bf56a046dce359daf0e5d5dd85e5a033d` | [Custom COPYRIGHT terms](https://github.com/js0nwu/webui/blob/main/COPYRIGHT.txt), underlying website copyrights retained. User explicitly accepted terms in this session | train only, approximately 20k published rows | Four Parquet shards ~1.308 GB; downloaded first shard 315,882,468 bytes (0.316 GB) | Public, not gated; selected 300 desktop records; PARTIAL pending mapping review | Generic roles and pixel xyxy boxes; no original page/domain ID; no verified MENU/DOWNLOAD_CONTROL mapping |
| WebUI full 7k / BIG Lab, CMU | [biglab/webui-7k](https://huggingface.co/datasets/biglab/webui-7k) | `60f7b3c4b9409f75551664adc1564625dfc33c2e` | Same custom copyright terms | train archive, original domain-group split project | 8.36 GB, split ZIP volumes | Inspected, not downloaded: element subset preferred | Original archive has richer source assets; exceeds initial budget if downloaded whole |

## Source inspection and format decisions

Mind2Web official README defines task fields `annotation_id`, `website`, `domain`, `subdomain`,
`confirmed_task`, `action_reprs`, and ordered `actions`. Operations are CLICK, TYPE, SELECT;
`original_op` can include HOVER/ENTER already mapped upstream to CLICK. Targets are DOM candidate metadata,
not NeuroPilot bounding boxes. Dataset-server Parquet metadata reports `partial: true`; nevertheless the
selected pinned shards contain all 1,009 official training task records. Completeness here concerns task/action
metadata, not a claim that the full original HTML/trace collection was acquired. No authentication was needed.

The original Mind2Web JSON files are large. The official Hugging Face conversion branch is a selective
compressed distribution under the same repository. A first 100-task sample was parsed before expansion.
Eight raw Parquet files remain unchanged. Low-level Parquet column projection avoids materializing HTML
while processing. No repository training code was executed.

WebUI schema was inspected on the official HF viewer and corroborated by
[the source conversion script](https://github.com/js0nwu/webui/blob/main/scripts/screenrecognition/generate_dataset_web.py)
and crawler code, saved as reference material. `labels` is a list of role lists; boxes are parallel lists
of absolute pixel `[x1,y1,x2,y2]`, not normalized coordinates. `borderBoxes` is used for control extent.
`key_name` identifies a viewport profile, not a website. Four desktop renderings and two mobile/tablet
profiles recur. The final selection uses only `default_1280-720`, plus exact/pHash duplicate filtering;
1871 source rows were scanned, 8 similar candidates skipped.
No download of the full original archive or additional deferred dataset occurred.

Initial acquisition budget: 5,000,000,000 bytes of new raw transfers. Public raw files total 1,169,552,779 bytes (1.170 GB).
Actual manifest transfer accounting and separate extracted/archived/environment sizes are in
`reports/statistics/storage.json`. Raw sources, partials, manifests, and processed outputs are separate.

## Download inventory

| Local file | Bytes | SHA-256 | Verification |
|---|---:|---|---|
| `data\raw\mind2web\0000.parquet` | 86,972,884 | `36bc65596de703efaf2f121a4090d7bff2ef86db1047128a03e8582b213a32fd` | publisher SHA-256 verified |
| `data\raw\mind2web\0001.parquet` | 89,216,455 | `1f3e0b2350d6fb873c22229a574395154b7e528455152f1ce1527e66c0cbe425` | publisher SHA-256 verified |
| `data\raw\mind2web\0002.parquet` | 87,372,203 | `827be1909024192a47417a34e57db47bfb0280f0108d434c1478ab82682339e9` | publisher SHA-256 verified |
| `data\raw\mind2web\0003.parquet` | 92,988,130 | `f69e44c3476c3fa542f872ecbf02b02bac411468f6dd68e8951ba4c930949141` | publisher SHA-256 verified |
| `data\raw\mind2web\0004.parquet` | 84,441,056 | `2f93de1c13923ecd950fca34677e3ba29b7185b42455ccc3d62c5304cd42c149` | publisher SHA-256 verified |
| `data\raw\mind2web\0005.parquet` | 84,788,701 | `40ba1fd9e165bfc51e7005e25688376f65a204d0eac0e16f15f7032d16537f64` | publisher SHA-256 verified |
| `data\raw\mind2web\0006.parquet` | 163,755,863 | `798487a7a850570ab44e43fc9a9f9f9336ba8a674b9a350894ac2dab7052fc73` | publisher SHA-256 verified |
| `data\raw\mind2web\0007.parquet` | 164,135,019 | `aa69e54055ebf433c961b0ee3aeabaf7cd58802cb6333675e28f283d2855d0ac` | publisher SHA-256 verified |
| `data\raw\webui\train-00000-of-00004.parquet` | 315,882,468 | `5e6ec637da2c4f455793fa68358eca8d092e38b4a4026fbabdd82a5acd2ffdd1` | publisher SHA-256 verified |

Every scripted HTTP acquisition is recorded in `data/interim/download_manifests/files.json` with URL,
status, size, hash, timestamps, and transfer bytes. Metadata snapshots pin original and conversion revisions.
Interrupted transfers remain `.part` files and use ETag/Last-Modified with Range/If-Range when supported.
An HTTP 200 response restarts instead of appending. Unknown or changed existing files are preserved.

For external screenshots, Python documentation is licensed under PSF v2, with code examples additionally
under Zero Clause BSD: [copyright](https://docs.python.org/3.11/copyright.html),
[licence](https://docs.python.org/3.11/license.html). Its [robots file](https://docs.python.org/robots.txt)
did not disallow the selected 3.11 paths at collection. NumPy and pandas publish BSD terms; Matplotlib's
licence explicitly includes associated documentation. Licence HTML and robots snapshots, SHA-256 hashes,
and per-path policy decisions are in `data/interim/download_manifests/external_policy/` and
`reports/statistics/external_policy.json`. Capture allowlist is in `configs/external_sources.json`.
All selected paths were checked; no explicit training-denial content signal was present for them.
Screenshots preserve visible attribution; do not infer permission for unrelated sites.

| External page family | Actual screenshots | Candidate split | Official terms |
|---|---:|---|---|
| python_documentation | 12 | val | [Terms](https://docs.python.org/3.11/license.html) |
| numpy_documentation | 6 | test | [Terms](https://numpy.org/doc/stable/license.html) |
| pandas_documentation | 6 | train | [Terms](https://pandas.pydata.org/docs/getting_started/overview.html) |
| matplotlib_documentation | 6 | train | [Terms](https://matplotlib.org/stable/project/license.html) |

## Phase 1 validation-only extension

Twelve original, local Orchid portal views were captured for missing validation proposal classes. Source: `fixtures/validation_portal/index.html`, SHA-256 `2b3c3c9f4f2b169b48bc8e1b323e748988ada3befb416890c5b2070d7fc8891f`. Separate metadata: `data/raw/custom_screenshots/phase1_validation_metadata.jsonl`, SHA-256 `337bf500d5d6509ad6370043e56e2124ffb861c49ba0ee2e6736229f32fee04e`. The original synthetic text, styling and sample downloads contain no private or third-party website content. Group `phase1_validation_orchid_v1` is validation-only and remains pending human review. All original 414 assignments and public revisions are unchanged. Current combined count: 426 images; candidate splits: {'train': 372, 'val': 24, 'test': 30}. Synthetic validation does not establish real-world generalization.
