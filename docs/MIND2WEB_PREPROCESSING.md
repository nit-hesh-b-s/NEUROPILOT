# Mind2Web preprocessing

Status: COMPLETE for official training task/action metadata, not evaluation or full traces.
Source: [osunlp/Mind2Web](https://huggingface.co/datasets/osunlp/Mind2Web).
Original revision `17ece8eb89862368edc0cc806acee6fca5163474`; pinned conversion revision `9ff9f33b028fc6c4ec1d64678bed7f38b91f9a73`.

Actual tasks: **1009**; ordered actions: **7775**; websites: **73**.
Source splits: `{'train': 1009}`. Invalid records: **0**.
Unsupported normalized operation types: `{}`.

| Operation | Count |
|---|---:|
| SELECT | 326 |
| CLICK | 6,513 |
| TYPE | 936 |

Raw Parquet remains under `data/raw/mind2web/`. Processed `tasks.jsonl` retains source task IDs,
website/domain/subdomain, task text, ordered actions, source split, raw filename, and exact source revision.
`actions.jsonl` flattens those ordered actions with their task ID/index. Each action preserves its ID,
normalized and original operation, value, human-readable target representation, and positive DOM candidates
(including original serialized attributes). `mapping_candidates.jsonl` contains one **unlabelled** review
candidate per task; no intent, BIO tag, browser coordinate, or detector class is inferred.

HTML, cleaned HTML, and negative candidates are omitted from processed output; they are not needed for
this supplementary metadata foundation. Raw artifacts remain unchanged. Missing-field and action-alignment
errors are rejected and listed in `reports/statistics/mind2web.json`; none occurred in the acquired train data.
The publisher's evaluation splits remain separate and were not downloaded or repurposed.

Reproduce: `python scripts/inspect_sources.py`, `python scripts/download_mind2web.py` for the first
compressed sample, then `python scripts/download_mind2web.py --expand`. Use `--preprocess-only` offline.
Unit tests use independent synthetic records and verify order, provenance, unsupported-operation preservation,
missing fields, and action alignment. The real-data validator checks task uniqueness and flattened action order.
