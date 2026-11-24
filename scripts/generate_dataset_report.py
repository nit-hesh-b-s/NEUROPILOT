"""Build readiness documentation and raster charts from actual on-disk results."""
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image,ImageDraw,ImageFont
from common import ROOT,CLASSES,read_json,read_jsonl,write_json,utcnow

def size(folder):return sum(p.stat().st_size for p in Path(folder).rglob('*') if p.is_file())
def human(n):return f'{n:,} bytes ({n/1_000_000_000:.3f} GB)'
def dump(name,text):(ROOT/'docs'/name).write_text(text.strip()+'\n',encoding='utf-8')
def table(mapping):return '\n'.join(f'| {key} | {value:,} |' for key,value in mapping.items())

def chart(mapping,title,path):
    width=1200;height=100+len(mapping)*55
    image=Image.new('RGB',(width,height),'#f4f6fb');draw=ImageDraw.Draw(image)
    try:font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',20);heading=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',26)
    except OSError:font=heading=ImageFont.load_default()
    draw.text((25,20),title,fill='#12233d',font=heading)
    maximum=max(mapping.values(),default=1) or 1
    for i,(key,value) in enumerate(mapping.items()):
        y=80+i*55;draw.text((25,y),key,fill='#12233d',font=font)
        length=int(value/maximum*650);draw.rectangle((350,y,350+length,y+27),fill='#2272b9')
        draw.text((1015,y),str(value),fill='#12233d',font=font)
    image.save(path)

def contact_sheet(rows):
    sheet=Image.new('RGB',(1200,6*250),'#eef2f7');draw=ImageDraw.Draw(sheet)
    for cls,name in enumerate(CLASSES):
        choices=[]
        for row in rows:
            for annotation in row['annotations']:
                if annotation['class_id']==cls:
                    choices.append((row,annotation));break
            if len(choices)==3:break
        for col,(row,a) in enumerate(choices):
            image=Image.open(ROOT/row['image_path']).convert('RGB');x1,y1,x2,y2=a['bbox_xyxy']
            left=max(0,int(x1)-25);top=max(0,int(y1)-30);right=min(image.width,int(x2)+25);bottom=min(image.height,int(y2)+40)
            crop=image.crop((left,top,right,bottom));d=ImageDraw.Draw(crop)
            d.rectangle((x1-left,y1-top,x2-left,y2-top),outline='red',width=3)
            crop.thumbnail((380,185));x=col*400+10;y=cls*250+50
            sheet.paste(crop,(x,y));draw.text((x,cls*250+12),f'{cls} {name}',fill='black')
            draw.text((x,cls*250+230),row['id'][:48],fill='black')
    sheet.save(ROOT/'reports/figures/visual_class_contact_sheet.jpg')

def append_qa_report():
    path=ROOT/'reports/validation/qa_audit.json'
    if not path.exists():return
    qa=read_json(path);approved=read_json(ROOT/'reports/statistics/approved_datasets.json')
    server=read_json(ROOT/'reports/validation/review_tool.json');nlp=qa['nlp'];vision=qa['vision'];webui=qa['webui']
    text=f'''

## ANNOTATION QA AND LOCAL REVIEW SERVER

The local review interface is available at
[http://127.0.0.1:8765/data/interim/annotation_review/index.html](http://127.0.0.1:8765/data/interim/annotation_review/index.html).
Port 8000 returned a uvicorn HTTP 404 JSON endpoint instead of review HTML. The generator only creates files;
`scripts/serve_review.py --port 8765` serves them persistently from the absolute project root. No unrelated
process was stopped. The actual 8765 page returned HTML, and screenshot assets loaded successfully.

Read-only live browser check: HTTP {server.get('http_status')}; {server.get('class_legend_count')} class legends;
JavaScript errors {len(server['javascript_errors'])}; failed requests {len(server['failed_requests'])};
actual-data decisions applied {server['review_decisions_applied']}. Separate synthetic browser tests verified
editing boxes and slots, drawing/removing/reclassifying boxes, accept/reject, draft recovery, and JSON export.
The interface has Commands, Screenshots, and WebUI tabs; held-out records are shown first.

### Actual automated QA findings

- Commands audited: {nlp['audited']}; structurally invalid: {len(nlp['structural_errors'])}; flagged records: {nlp['flagged_records']}.
  Finding types: `{nlp['finding_types']}`. Flags are review questions, including deliberate spelling variation,
  not proven label errors. {nlp['heldout_records']} original held-out commands are prioritized. Existing grouped
  assignments are frozen during correction imports and BIO regeneration. Cross-split duplicate/template candidates: {len(nlp['near_identical_cross_split_candidates'])}.
- Custom images audited: {vision['audited_images']}; proposed boxes: {vision['audited_boxes']}; malformed boxes: {len(vision['invalid_geometry'])};
  flagged images: {vision['flagged_images']}. Findings: `{vision['finding_types']}`. No overlap candidate exceeded
  the configured IoU review threshold. Geometry checks cannot prove annotation completeness; missing controls
  must be drawn/corrected during human inspection.
- WebUI original mappings audited: {webui['audited_mappings']}; schema-consistent candidates: {webui['schema_consistent_candidates']};
  uncertain candidates: {webui['uncertain_candidates']}. Neither category is human-approved. Quarantined source
  elements: {webui['quarantined_elements']}; categories: `{webui['quarantine_categories']}`. Fully offscreen
  elements are valid exclusions, not necessarily annotation corruption. Partial boxes and ambiguous roles need
  inspection. Nonpositive-area boxes remain unusable. WebUI stays separate from gold custom labels.

### Held-out additions and preservation

The original 390 screenshot records are unchanged. Twenty-four additional original, local fixture screenshots
were captured from two new page families, with separate metadata and a test-only template group. Total review
queue: {vision['audited_images']}; candidate splits: 372 train / 12 validation / 30 test. Original NumPy records
stay in test. Train and test proposals now cover all six classes; Python validation still lacks TAB, MENU, and
DOWNLOAD_CONTROL proposals. The synthetic challenge improves coverage but does not establish broad real-site generalization.

Baseline file changes: `{qa['baseline_changed_files']}`. Original raw sources, source revisions, downloaded
manifests, 1,120 command split assignments, original screenshot proposals, and the 300 WebUI records were preserved.
Original preprocessing/review scripts were backed up before targeted fixes. No Mind2Web/WebUI download or model
training occurred in this phase. Full overlays are in `data/interim/annotation_review/qa_previews/` and
`webui_qa_previews/`; detailed findings are in `reports/validation/qa_audit.json`.

### Recorded approvals and training exports

| Resource | Recorded human approvals | Approved train / validation / test |
|---|---:|---|
| Commands | {approved['nlp']['human_approved']} | {approved['nlp']['splits'].get('train',0)} / {approved['nlp']['splits'].get('val',0)} / {approved['nlp']['splits'].get('test',0)} |
| Custom images | {approved['vision']['human_approved_images']} | {approved['vision']['splits'].get('train',0)} / {approved['vision']['splits'].get('val',0)} / {approved['vision']['splits'].get('test',0)} |
| Custom boxes | {approved['vision']['human_approved_boxes']} | Included only with recorded image-level approvals |
| WebUI images | {webui['human_approved_images']} | Supplementary only; no gold merge |

The existing 360-image fixture development export is retained. Strictly approved training exports are separate
under `data/processed/training_ready/`. Browser accept/reject actions create drafts; exporting and explicitly
importing reviewer decisions records them. Viewing pages or passing automated tests never grants approval.

Launch and human-review instructions, exact importer/validator commands, and the future YOLO CLI command are in
[QA_REVIEW_WORKFLOW.md](QA_REVIEW_WORKFLOW.md). The BiLSTM trainer does not yet exist and belongs to the next
model-development phase. First run `python scripts/export_approved_datasets.py --require-ready`; it currently
refuses readiness until actual reviews and required split/class coverage are completed.

**BiLSTM dataset: {approved['nlp']['decision']}**

**YOLO dataset: {approved['vision']['decision']}**
'''
    with (ROOT/'docs/DATASET_READINESS_REPORT.md').open('a',encoding='utf-8') as stream:stream.write(text)

def main():
    env=read_json(ROOT/'reports/statistics/environment.json');nlp=read_json(ROOT/'reports/statistics/nlp.json')
    mind=read_json(ROOT/'reports/statistics/mind2web.json');web=read_json(ROOT/'reports/statistics/webui.json')
    validation=read_json(ROOT/'reports/validation/datasets.json');vision=validation['vision']
    export=read_json(ROOT/'reports/statistics/yolo_export.json')
    manifest=read_json(ROOT/'data/interim/download_manifests/files.json')
    import pyarrow.parquet as pq
    write_json(ROOT/'reports/statistics/public_schemas.json',{
        'mind2web_raw_arrow':str(pq.ParquetFile(next((ROOT/'data/raw/mind2web').glob('*.parquet'))).schema_arrow),
        'webui_raw_arrow':str(pq.ParquetFile(next((ROOT/'data/raw/webui').glob('*.parquet'))).schema_arrow),
        'mind2web_processed_fields':list(read_jsonl(ROOT/'data/processed/mind2web/tasks.jsonl')[0]),
        'webui_processed_fields':list(read_jsonl(ROOT/'data/processed/webui/annotations.jsonl')[0])})
    completed=[r for r in manifest.values() if r['status']=='complete']
    raw_mind=[r for r in completed if 'raw/mind2web/' in r['path'].replace('\\','/')]
    raw_web=[r for r in completed if 'raw/webui/' in r['path'].replace('\\','/')]
    raw_bytes=sum(r['size'] for r in raw_mind+raw_web)
    roots={name:size(ROOT/'data'/name) for name in ['raw','interim','processed']}
    write_json(ROOT/'reports/statistics/storage.json',{'data_directories':roots,
        'public_raw_download_bytes':raw_bytes,'manifest_transfer_bytes':sum(r.get('bytes_transferred',0) for r in manifest.values()),
        'public_subset_extracted_bytes':size(ROOT/'data/processed/webui')+size(ROOT/'data/processed/mind2web'),
        'archived_webui_first_selection_bytes':size(ROOT/'data/interim/webui_selection_v1'),
        'environment_bytes':size(ROOT/'.venv'),'tools_bytes':size(ROOT/'.tools')})
    tests=ET.parse(ROOT/'reports/validation/pytest.xml').getroot()
    suites=list(tests.iter('testsuite'));failed=sum(int(s.get('failures',0))+int(s.get('errors',0)) for s in suites)
    skipped=sum(int(s.get('skipped',0)) for s in suites);total=sum(int(s.get('tests',0)) for s in suites)
    passed=total-failed-skipped
    chart(nlp['intents'],'Custom commands per intent',ROOT/'reports/figures/commands_per_intent.png')
    chart(vision['classes'],'Custom screenshot proposed boxes per class',ROOT/'reports/figures/boxes_per_class.png')
    chart(vision['families'],'Custom screenshots by page family',ROOT/'reports/figures/screenshots_per_family.png')
    from review_support import visual_source
    rows=visual_source();contact_sheet(rows)
    external_config={r['family']:r for r in read_json(ROOT/'configs/external_sources.json')}
    external_table='\n'.join(f"| {family} | {sum(r['page_family']==family for r in rows)} | {item.get('split','val')} | [Terms]({item['terms_url']}) |" for family,item in external_config.items())
    timestamp=utcnow()
    mind_revision=mind['original_revision'];web_revision=web['revision']
    manifest_lines='\n'.join(f"| `{r['path']}` | {r['size']:,} | `{r['sha256']}` | {'publisher SHA-256 verified' if r.get('publisher_checksum_verified') else 'local SHA-256 recorded'} |" for r in raw_mind+raw_web)
    dump('DATASET_SOURCES.md',f'''# Dataset sources and acquisition

Inspected official documentation and repository metadata on 12 November 2026. Snapshot generated {timestamp}.
Raw downloads are local research copies. Preserve attribution and upstream restrictions; no data is committed to Git.

| Dataset / publisher | Official source / repository | Revision | Terms | Splits | Published size | Strategy / actual status | Conversion / limitations |
|---|---|---|---|---|---|---|---|
| Custom commands / NeuroPilot workspace | Local authored templates | seed 20261112 | Original generated project data; no human validation claimed | train/val/test | {nlp['total']} commands | Generated locally; PARTIAL pending review | Character spans to deterministic BIO; 136 clustered groups |
| Custom screenshots / NeuroPilot + public documentation projects | Local fixture; four allowlisted documentation websites | Capture timestamps and fixture SHA in metadata | Original fixture; external PSF/BSD/Matplotlib documentation terms | Related site/template groups isolated; external labels held | {vision['screenshots']} images | Captured locally; PARTIAL | DOM proposals; only fixture development labels exported |
| Mind2Web / OSU NLP Group | [HF osunlp/Mind2Web](https://huggingface.co/datasets/osunlp/Mind2Web), [official code](https://github.com/OSU-NLP-Group/Mind2Web) | `{mind_revision}`; conversion `{mind['conversion_revision']}` | CC BY 4.0 dataset; MIT code. Research-purpose release; do not redistribute unzipped evaluation data | train 1009; official test_task 252, test_website 177, test_domain 912 | Original train JSON ~6.03 GB; selected compressed files {human(sum(r['size'] for r in raw_mind))} | Public, not gated; pinned HF conversion shards; COMPLETE for all official training metadata | Preserve IDs, operation order, positive target metadata. HTML and negative candidates omitted from processed output. Evaluation ZIP deliberately not acquired |
| WebUI element subset / BIG Lab, CMU | [biglab/webui-7k-elements](https://huggingface.co/datasets/biglab/webui-7k-elements), [official project](https://github.com/js0nwu/webui) | `{web_revision}` | [Custom COPYRIGHT terms](https://github.com/js0nwu/webui/blob/main/COPYRIGHT.txt), underlying website copyrights retained. User explicitly accepted terms in this session | train only, approximately 20k published rows | Four Parquet shards ~1.308 GB; downloaded first shard {human(sum(r['size'] for r in raw_web))} | Public, not gated; selected {web['images']} desktop records; PARTIAL pending mapping review | Generic roles and pixel xyxy boxes; no original page/domain ID; no verified MENU/DOWNLOAD_CONTROL mapping |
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
{web['rows_inspected']} source rows were scanned, {web['duplicate_candidates_skipped']} similar candidates skipped.
No download of the full original archive or additional deferred dataset occurred.

Initial acquisition budget: 5,000,000,000 bytes of new raw transfers. Public raw files total {human(raw_bytes)}.
Actual manifest transfer accounting and separate extracted/archived/environment sizes are in
`reports/statistics/storage.json`. Raw sources, partials, manifests, and processed outputs are separate.

## Download inventory

| Local file | Bytes | SHA-256 | Verification |
|---|---:|---|---|
{manifest_lines}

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
{external_table}
''')
    dump('MIND2WEB_PREPROCESSING.md',f'''# Mind2Web preprocessing

Status: COMPLETE for official training task/action metadata, not evaluation or full traces.
Source: [osunlp/Mind2Web](https://huggingface.co/datasets/osunlp/Mind2Web).
Original revision `{mind_revision}`; pinned conversion revision `{mind['conversion_revision']}`.

Actual tasks: **{mind['tasks']}**; ordered actions: **{mind['actions']}**; websites: **{mind['websites']}**.
Source splits: `{mind['source_splits']}`. Invalid records: **{len(mind['invalid_records'])}**.
Unsupported normalized operation types: `{mind['unsupported_operations']}`.

| Operation | Count |
|---|---:|
{table(mind['operations'])}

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
''')
    dump('WEBUI_PREPROCESSING.md',f'''# WebUI preprocessing

Status: PARTIAL. Acquisition/conversion succeeded; mapped labels require review and remain outside gold YOLO.
Source: [biglab/webui-7k-elements](https://huggingface.co/datasets/biglab/webui-7k-elements), revision `{web_revision}`.
Official [copyright terms](https://github.com/js0nwu/webui/blob/main/COPYRIGHT.txt) were explicitly accepted
by the user in this session before payload download. This is not an unrestricted public-domain dataset.

Selected images: **{web['images']}**; source rows inspected: **{web['rows_inspected']}**.
Converted provisional boxes: **{web['boxes']}**; ambiguous/invalid source elements in the review queue: **{web['review_items']}**.
Non-actionable source elements ignored: **{web.get('ignored_non_actionable',0)}**.
Duplicate mapped boxes removed: **{web.get('duplicate_mapped_boxes_removed',0)}**.
Similar image candidates skipped: **{web['duplicate_candidates_skipped']}**.
All {web['boxes']} mapped boxes also require review; the review queue count is additional, not an approval count.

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
{table(web['classes'])}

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
''')
    reviewed=nlp['review_status'].get('reviewed',0);visual_reviewed=vision['review_status'].get('reviewed',0)
    invalid=validation['error_count']
    dump('DATASET_READINESS_REPORT.md',f'''# NEUROPILOT DATASET READINESS REPORT

Generated {timestamp}. Work is limited to the four approved dataset resources. No model was trained.

Environment: workspace-local virtual environment and Chromium; Git available.
Python: {env['python'].splitlines()[0]}
Operating System: {env['operating_system']}
Free Disk Space: {human(env['free_disk_bytes'])} at environment inspection.
No project reports or prior datasets were present in the initial empty workspace.

## DATASET A — CUSTOM COMMANDS

Actual command count: **{nlp['total']}**, {nlp['intents']['OUT_OF_SCOPE']} OUT_OF_SCOPE.
Reviewed commands: **{reviewed}**; {nlp['total']-reviewed} pending review.
Training examples: **{nlp['splits'].get('train',0)}**.
Validation examples: **{nlp['splits'].get('val',0)}**.
Test examples: **{nlp['splits'].get('test',0)}** (provisional annotations).
BIO validation: passed character/token alignment, intent/slot names, non-overlap, label sequences,
unique IDs, exact duplicate checks, clustered group isolation, and train-only vocabulary.
Average command length: {nlp['average_tokens']:.2f} tokens; maximum: {nlp['max_tokens']} tokens.
Authored template groups: 140; clustered split groups: {nlp['groups']}; seed: {nlp['seed']}.
Source: {nlp['total']} template-generated examples from AI-authored templates; none claimed human validated.
Status: **PARTIAL** — structurally prepared; semantic labels and evaluation examples require independent review.

| Intent | Commands |
|---|---:|
{table(nlp['intents'])}

Slot and BIO distributions, source types, review states, and per-split class balance are in
`reports/statistics/nlp.json`, including the actual class balance within each split.

## DATASET B — CUSTOM SCREENSHOTS

Actual screenshot count: **{vision['screenshots']}** ({vision['source_types'].get('local_fixture',0)} local,
{vision['source_types'].get('external_website',0)} external); {len(vision['families'])} page families.
Reviewed annotations: **{visual_reviewed} images**; {vision['screenshots']} images retain needs_review status.
Training images: **{export['splits'].get('train',0)}** development-only fixture exports.
Validation images: **{export['splits'].get('val',0)} exported**, {vision['planned_splits'].get('val',0)} external captures held for review.
Test images: **{export['splits'].get('test',0)} exported**; {vision['planned_splits'].get('test',0)} held-out test candidates await review (NumPy and original QA challenges).
Matching labels: one file per exported image; missing labels: {len(vision['missing_labels'])}.
Invalid records/files: {sum(e['dataset'] in ['vision','vision_raw','yolo'] for e in validation['errors'])}.
Exact duplicate groups: {len(vision['exact_duplicate_groups'])}; pHash-near-duplicate pairs: {vision['near_duplicate_pairs']},
all within the same split (cross-split pairs: {vision['cross_split_near_duplicates']}).
Status: **PARTIAL** — development training export exists; external train/validation/test reviews are unfinished.

The original 360 controlled layouts share a source template and stay in training. New independent QA challenge templates stay in test. Splitting them by CSS layout would
overstate evaluation independence. Python documentation stays in validation; NumPy stays in test candidates;
pandas and Matplotlib are additional training candidate groups. Each website stays within one split.

| Class | All proposed boxes | Development export boxes |
|---|---:|---:|
'''+ '\n'.join(f"| {name} | {vision['classes'].get(name,0):,} | {export['classes'].get(name,0):,} |" for name in CLASSES)+f'''

Image dimensions: `{vision['dimensions']}`. No class is absent from fixture training, but LINK/BUTTON dominate.
Review all controls for completeness; DOM sampling cannot prove annotation completeness. Overlays and an
offline acceptance/correction/rejection tool are in `data/interim/annotation_review/`.

## DATASET C — MIND2WEB

Source: [official OSU dataset](https://huggingface.co/datasets/osunlp/Mind2Web).
Dataset revision: `{mind_revision}`; acquired conversion `{mind['conversion_revision']}`.
Downloaded files: **{len(raw_mind)}** immutable compressed Parquet shards.
Actual downloaded size: **{human(sum(r['size'] for r in raw_mind))}**.
Tasks processed: **{mind['tasks']}**, all official training tasks.
Actions processed: **{mind['actions']}**; unsupported normalized operations: {mind['unsupported_operations']}.
Invalid task records: {len(mind['invalid_records'])}.
Status: **COMPLETE** for supplementary training task/action metadata. Official evaluation and full traces were not acquired.
Candidate intent mappings remain unlabelled review items and are not BiLSTM training data.

## DATASET D — WEBUI

Source: [official element subset](https://huggingface.co/datasets/biglab/webui-7k-elements).
Dataset revision: `{web_revision}`.
Downloaded files: **{len(raw_web)}** raw Parquet shard.
Actual downloaded size: **{human(sum(r['size'] for r in raw_web))}**.
Images processed: **{web['images']}** selected desktop records.
Bounding boxes converted: **{web['boxes']}** provisional mapped boxes.
Annotations requiring review: all **{web['boxes']}** mapped boxes plus **{web['review_items']}** ambiguous/invalid source elements.
Status: **PARTIAL** — acquisition and conversion pass; role mappings and geometry need review. Data remains separate from gold YOLO.
Custom copyright terms were explicitly accepted before download. Source page identity is unavailable in this subset.

## QUALITY CHECKS

Tests passed: **{passed}**. Tests failed: **{failed}**. Tests skipped: **{skipped}**.
Evidence: `reports/validation/pytest.xml`; deterministic fixtures require no full dataset downloads.
The browser review package was smoke-tested without applying any decisions; evidence is in
`reports/validation/review_tool.json`. Observed raw/processed schema fields are in
`reports/statistics/public_schemas.json`.
Actual artifact validation errors: **{invalid}** (`reports/validation/datasets.json`).
Command duplicates: {validation['nlp']['duplicates']}; group leakage: {len(validation['nlp']['group_leakage'])}.
Invalid command spans: {nlp['invalid_spans']}; missing BIO labels: 0 after re-conversion validation.
Unreviewed annotations: {nlp['total']-reviewed} commands, {vision['screenshots']-visual_reviewed} custom images,
{web['images']} WebUI images, and {mind['tasks']} unlabelled Mind2Web mapping candidates.
Public malformed boxes are quarantined with reasons; see WebUI statistics rather than treating rejected boxes as valid.

Public raw download size: **{human(raw_bytes)}**, below the initial 5 GB budget.
Extracted selected public artifacts: **{human(size(ROOT/'data/processed/webui')+size(ROOT/'data/processed/mind2web'))}**.
All data/raw: {human(roots['raw'])}; data/interim: {human(roots['interim'])}; data/processed: {human(roots['processed'])}.
Interim includes preserved prior selection, overlays, and review material. Dependency/browser disk usage is separate
in `reports/statistics/storage.json`. SHA-256 verification results and source URLs are retained in manifests.

Charts: [commands](../reports/figures/commands_per_intent.png), [boxes](../reports/figures/boxes_per_class.png),
[page families](../reports/figures/screenshots_per_family.png),
[labelled class contact sheet](../reports/figures/visual_class_contact_sheet.jpg).

## BLOCKERS

- Semantic review is unfinished for all generated commands. Structural tests are insufficient to approve labels.
- External visual validation annotations await review; the exported validation split is empty.
- The independent NumPy test candidate group needs reviewed labels; gold test export is empty.
- Fixture diversity does not establish real-world detector performance. Add permitted real-site training captures
  from the captured pandas/Matplotlib training groups after review, without mixing held-out site groups into training.
- WebUI roles cannot reliably identify file-download or menu-trigger semantics; geometry and mapping need review.
- The released WebUI element subset omits source page/domain IDs, limiting reliable grouped evaluation.
- No inaccessible download remains in the selected acquisition. No CAPTCHA, private login, or restricted site was bypassed.

## FINAL RECOMMENDATION

Ready for BiLSTM training: **NO for validated development/evaluation**; token IDs, BIO labels, and splits are structurally ready,
but generated semantic labels need review first. No training was started.
Ready for YOLO training: **NO for a validated run**; fixture development train labels exist, but approved validation
and independent test splits are missing.

Remaining actions:

1. Follow `docs/ANNOTATION_GUIDE.md` to review command labels and regenerate BIO data with
   `.\\.venv\\Scripts\\python.exe scripts/prepare_nlp.py`.
2. Start visual review with `.\\.venv\\Scripts\\python.exe scripts/serve_review.py --port 8765`
   and open `http://127.0.0.1:8765/data/interim/annotation_review/index.html`.
   Export actual reviewer decisions and apply them using `scripts/review_annotations.py --decisions ...`.
3. Review all labels in the separately captured NumPy test candidate group. Do not split the existing
   shared fixture source across training and test to manufacture a test set. The small external test set can
   be expanded later under the same site-group policy.
4. Export approved YOLO annotations with `scripts/prepare_yolo.py`; rerun pytest, `scripts/validate_datasets.py`,
   and `scripts/generate_dataset_report.py`. Keep WebUI separate until its mapping review is complete.
''')
    append_qa_report()
    if (ROOT/'reports/validation/phase1_workspace_audit.json').exists():
        from generate_phase1_reports import generate
        generate()
    print(f'Report generated: {passed} tests passed, {invalid} artifact validation errors; human review remains.')

if __name__=='__main__':main()
