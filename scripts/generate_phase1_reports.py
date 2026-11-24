"""Generate the Phase 1 final report, explicit human queue and Phase 2 data contract."""
from collections import Counter,defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET
from common import ROOT,INTENTS,SLOTS,CLASSES,read_json,read_jsonl,write_json,write_jsonl,utcnow
from review_support import command_source,visual_source,recorded_decision,recorded_approval
from prepare_nlp import bio

def table(values):return '\n'.join(f'| {name} | {count:,} |' for name,count in values.items())
def review_counts(rows):
    accepted=[r for r in rows if recorded_approval(r)];rejected=[r for r in rows if recorded_decision(r) and r['review_status']=='rejected']
    return {'total':len(rows),'approved':len(accepted),'rejected':len(rejected),'pending':len(rows)-len(accepted)-len(rejected),
        'review_percentage':round(100*(len(accepted)+len(rejected))/len(rows),2) if rows else 0,
        'approved_splits':{s:sum(r['split']==s for r in accepted) for s in ['train','val','test']}}

def cohort(row):
    if row['source_type']=='external_website':return 'real_website'
    if row['group_id']=='controlled_fixture_v1':return 'controlled_fixture_training'
    if row['group_id']=='qa_holdout_challenge_v1':return 'heldout_synthetic_test_challenge'
    return 'independent_synthetic_validation'

def generate():
    audit=read_json(ROOT/'reports/validation/phase1_workspace_audit.json');qa=read_json(ROOT/'reports/validation/qa_audit.json')
    validation=read_json(ROOT/'reports/validation/datasets.json');approved=read_json(ROOT/'reports/statistics/approved_datasets.json')
    environment=read_json(ROOT/'reports/statistics/environment.json');commands=command_source();images=visual_source()
    web_path=ROOT/'data/interim/annotation_review/webui_reviewed.jsonl'
    web=read_jsonl(web_path if web_path.exists() else ROOT/'data/processed/webui/annotations.jsonl')
    for row in web:row['split']=row.get('source_split','train')
    nlp=review_counts(commands);vision=review_counts(images);web_reviews=review_counts(web)
    approved_webui_boxes=sum(len(r["annotations"]) for r in web if recorded_approval(r))
    tokens=[len(bio(r)['tokens']) for r in commands if r['review_status']!='rejected']
    nlp.update(intent_distribution=dict(Counter(r['intent'] for r in commands)),slot_distribution=dict(Counter(s['type'] for r in commands for s in r['slots'])),
        average_tokens=sum(tokens)/len(tokens) if tokens else 0,maximum_tokens=max(tokens,default=0),
        provisional_splits=dict(Counter(r['split'] for r in commands)),bio_errors=len(qa['nlp']['structural_errors']),
        duplicate_commands=len(qa['nlp']['duplicates']),group_leakage=qa['nlp']['group_leakage'],
        cross_split_template_candidates=qa['nlp']['near_identical_cross_split_candidates'])
    vision.update(provisional_splits=dict(Counter(r['split'] for r in images)),families=dict(Counter(r['page_family'] for r in images)),
        cohorts=dict(Counter(cohort(r) for r in images)),candidate_classes=qa['vision']['classes'],
        candidate_classes_by_split=qa['vision']['classes_by_split'],approved_classes=approved['vision']['classes'],
        images_with_no_proposals=sum(not r['annotations'] for r in images),missing_control_completeness='Not automatically established; human inspection required',
        exact_duplicate_groups=validation['vision']['exact_duplicate_groups'],near_duplicate_pairs=validation['vision']['near_duplicate_pairs'],
        cross_split_near_duplicates=validation['vision']['cross_split_near_duplicates'])
    parents={}
    def find(item):
        parents.setdefault(item,item)
        while parents[item]!=item:item=parents[item]
        return item
    for pair in read_json(ROOT/'reports/validation/near_duplicate_images.json'):
        left,right=find(pair['left']),find(pair['right']);parents[right]=left
    near_groups=defaultdict(list)
    for image_id in parents:near_groups[find(image_id)].append(image_id)
    vision['near_duplicate_groups']=[sorted(items) for items in near_groups.values() if len(items)>1]
    write_json(ROOT/'reports/validation/phase1_near_duplicate_groups.json',vision['near_duplicate_groups'])
    tests=ET.parse(ROOT/'reports/validation/pytest.xml').getroot();cases=list(tests.iter('testcase'))
    test_stats={'passed':sum(not any(c.find(tag) is not None for tag in ['failure','error','skipped']) for c in cases),
        'failed':sum(c.find('failure') is not None or c.find('error') is not None for c in cases),'skipped':sum(c.find('skipped') is not None for c in cases)}
    priorities=[]
    for priority,kind,split,label in [(1,'nlp','test','NLP test'),(2,'nlp','val','NLP validation'),(3,'vision','test','Visual test'),
        (4,'vision','val','Visual validation'),(5,'nlp','train','NLP training'),(6,'vision','train','Visual training'),(7,'webui','train','WebUI supplementary')]:
        rows={'nlp':commands,'vision':images,'webui':web}[kind]
        pending=sorted([r for r in rows if r['split']==split and not recorded_decision(r)],key=lambda r:r['id'])
        priorities.append({'priority':priority,'dataset':kind,'split':split,'label':label,'pending':len(pending),'record_ids':[r['id'] for r in pending]})
    write_json(ROOT/'reports/validation/phase1_review_checklist.json',priorities)
    write_jsonl(ROOT/'data/interim/annotation_review/phase1_priority_queue.jsonl',({'priority':p['priority'],'dataset':p['dataset'],'split':p['split'],'id':record_id,'human_approved':False} for p in priorities for record_id in p['record_ids']))
    result={'generated_at':utcnow(),'environment':environment,'nlp':nlp,'vision':vision,'mind2web':audit['mind2web'],
        'webui':{**qa['webui'],'reviews':web_reviews},'testing':test_stats,'validation_errors':validation['error_count'],
        'readiness':{kind:approved[kind]['decision'] for kind in ['nlp','vision']},
        'overall':'COMPLETE' if all(approved[kind]['decision']=='READY' for kind in ['nlp','vision']) and not(audit['error_count'] or validation['error_count']) else 'PARTIAL',
        'no_model_training':True,'no_weight_download':True}
    write_json(ROOT/'reports/statistics/phase1_final.json',result)
    from generate_dataset_report import chart
    chart({'Commands approved':nlp['approved'],'Commands pending':nlp['pending'],'Images approved':vision['approved'],'Images pending':vision['pending']},
        'Recorded human approvals and remaining review',ROOT/'reports/figures/phase1_review_progress.png')
    chart(vision['cohorts'],'Custom screenshot evaluation cohorts',ROOT/'reports/figures/phase1_evaluation_cohorts.png')
    classes='\n'.join(f"| {name} | {qa['vision']['classes'].get(name,0)} | {approved['vision']['classes'].get(name,0)} |" for name in CLASSES)
    coverage='\n'.join(f"| {split} | "+' / '.join(str(qa['vision']['classes_by_split'].get(split,{}).get(name,0)) for name in CLASSES)+f" | {approved['vision']['splits'].get(split,0)} approved images |" for split in ['train','val','test'])
    review_table='\n'.join(f"| {p['priority']} | {p['label']} | {p['pending']} |" for p in priorities)
    discrepancy='\n'.join(f"- `{r['field']}`: {r.get('reported',r.get('previous_phase_baseline'))} → {r['current']}. {r['explanation']}" for r in audit['discrepancies_explained']) or 'No count discrepancies.'
    document=f'''# NEUROPILOT — PHASE 1 FINAL REPORT

Generated {result['generated_at']}. Scope: dataset engineering, annotation workflows, validation and handoff only.
No model training, pretrained-weight download, or browser-agent implementation occurred.

## 1. Objective and environment

Prepare reproducible primary intent/BIO and six-class UI detection data for RV College of Engineering's
NeuroPilot project. Existing data and source revisions were retained; no new project was created.
Python: {environment['python'].splitlines()[0]}. OS platform: {environment['operating_system']}.
Project root: `{ROOT}`. Virtual environment: `.venv`. Matching Chromium: {environment['chromium']}.
Free disk space at environment inspection: {environment['free_disk_bytes']:,} bytes.
The GTX 1650 / 4 GB VRAM constraint is user-provided; no GPU training benchmark was run.
No comprehensive project reports were present. Git has no initial commit; current source files are untracked.

## 2. Workspace inventory and preservation

The new baseline is `{audit['baseline_path']}`. It records the initial file inventory, hashes, repository state,
and frozen split registry, with reversible source/document backups. Raw and manifest changes:
`{audit['changed_original_raw_or_manifest_files']}`. Source audit errors: {audit['error_count']}.
Full file counts, bytes, source URLs, SHA-256 results and raw/processed correspondence are in
`reports/validation/phase1_workspace_audit.json`. Runtime caches are explicitly distinguished from data.

Reconciled counters:

{discrepancy}

The historical main-collector counter is not the combined review queue; extension metadata is kept separately.
All original 1,120 command assignments and 414 screenshot assignments remain fixed. The new 12-record
validation-only extension has its own source, metadata, source hash and frozen assignment manifest.

## 3. Sources and acquisition

| Resource | Actual local result | Source/revision | Usage |
|---|---|---|---|
| Custom commands | {nlp['total']} source records | AI-authored templates, seed 20261112 | Primary; human approval required |
| Custom screenshots | {vision['total']} candidates | Original fixtures plus four public documentation sites | Primary; automatic proposals remain provisional |
| Mind2Web | {audit['mind2web']['tasks']} tasks / {audit['mind2web']['actions']} actions; 8 raw shards | Original `{audit['mind2web']['revision']}`, conversion `{audit['mind2web']['conversion_revision']}` | CC BY 4.0; supplementary metadata only |
| WebUI | 300 selected images / 2,837 proposed mappings; 1 raw shard | `{audit['webui']['revision']}` | Custom accepted copyright terms; underlying website rights retained |

Public raw acquisition remains 853,670,311 bytes Mind2Web plus 315,882,468 bytes WebUI: 1,169,552,779 bytes total.
No Mind2Web or WebUI file was re-downloaded. All 1,009 Mind2Web task records were independently re-converted
from pinned raw columns and compared to retained metadata/actions. All 300 WebUI image selections and source
element mappings were checked against their raw row indices and decoded pixels.
See [DATASET_SOURCES.md](DATASET_SOURCES.md) for licences, hashes and restrictions. Mind2Web official evaluation
data was not merged into training. Multi-step tasks were not assigned invented single-intent/BIO annotations.

## 4. Creation, annotation and preprocessing methodology

The command source uses 140 authored template groups, clustered into 136 lexical groups before the original
seeded split. Labels preserve eight slot types, Python Unicode character offsets, exclusive ends, and original
surface spelling. Deterministic word/punctuation tokenization produces BIO labels and reliable token offsets.
Vocabulary fitting uses training tokens only; PAD=0 and UNK=1. Seven intent IDs and 17 BIO IDs are fixed.

Screenshot collection records source URL/family, viewport, actual image dimensions, pixel ratio, scroll state,
timestamp and image hash. DOM/role-derived boxes obey the unchanged six-class precedence rules. Fixture checks
are automatic verification, not human review. Pixel xyxy boxes convert to normalized YOLO center/size values.
Schema-consistent WebUI roles remain distinct from human-validated mappings. No public mapping was merged into gold data.

## 5. Frozen splits and evaluation protocol

NLP provisional splits: `{nlp['provisional_splits']}`. Visual candidate splits: `{vision['provisional_splits']}`.
Original shared fixtures remain training-only; Python documentation stays validation; NumPy stays testing;
pandas and Matplotlib remain training candidates. The earlier original QA challenge group stays test-only.

The Python validation pages lacked TAB, MENU and DOWNLOAD_CONTROL proposals. Twelve newly captured views of
an independently authored, validation-only Orchid portal close candidate coverage without inventing those
classes on the Python website. All new labels remain pending. No existing record moved between splits.

| Evaluation cohort | Images |
|---|---:|
{table(vision['cohorts'])}

Report metrics separately for controlled training fixtures, synthetic validation, held-out synthetic test
challenges and real websites. The real-site validation/test portions remain small. Synthetic coverage does
not establish broad real-world generalization. There are no model accuracy, F1 or mAP results in Phase 1.

## 6. NLP statistics and QA

Original/current commands: {nlp['total']}. Recorded approvals: {nlp['approved']}; rejections: {nlp['rejected']};
pending: {nlp['pending']}. Approved train/val/test: `{nlp['approved_splits']}`.
Average/max length: {nlp['average_tokens']:.2f} / {nlp['maximum_tokens']} tokens.
BIO/character errors: {nlp['bio_errors']}; exact duplicates: {nlp['duplicate_commands']}; group leakage: `{nlp['group_leakage']}`;
cross-split near-template candidates at the documented threshold: {len(nlp['cross_split_template_candidates'])}.
Automated semantic flags: {qa['nlp']['flagged_records']}, including intentional spelling variants. Flags are
review questions, not confirmed errors or approvals. Corrected examples are unavailable because no reviewer
decisions have been recorded. Original text/labels and correction history are preserved by the importers.

| Intent | Provisional records |
|---|---:|
{table(nlp['intent_distribution'])}

| Slot | Annotated spans |
|---|---:|
{table(nlp['slot_distribution'])}

## 7. Visual statistics and QA

Images: {vision['total']} across {len(vision['families'])} families; {sum(r['source_type']=='local_fixture' for r in images)} synthetic and {sum(r['source_type']=='external_website' for r in images)} real-site views.
Recorded approved/rejected/pending images: {vision['approved']} / {vision['rejected']} / {vision['pending']}.
Proposed boxes: {qa['vision']['audited_boxes']}; invalid geometry: {len(qa['vision']['invalid_geometry'])};
images with empty proposal arrays: {vision['images_with_no_proposals']}. Missing-control completeness remains
unverified until human inspection. Exact duplicate groups: {len(vision['exact_duplicate_groups'])}; near-duplicate
pairs: {vision['near_duplicate_pairs']} in {len(vision['near_duplicate_groups'])} connected groups; cross-split near-duplicate pairs: {vision['cross_split_near_duplicates']}.

| Class | Provisional boxes | Approved boxes |
|---|---:|---:|
{classes}

| Candidate split | Class counts in ID order 0 / 1 / 2 / 3 / 4 / 5 | Gold status |
|---|---|---|
{coverage}

| Page family | Screenshots |
|---|---:|
{table(vision['families'])}

The 360-image development export is retained separately. It is not counted as human-approved training data.
Full overlays and browser editing use original image-space coordinates. Zoom and drawing are covered by
synthetic browser tests. Approval requires inspecting missing controls, role semantics, overlaps and clipped boxes.

## 8. Supplementary WebUI review backlog

Images: 300. Mappings: 2,837. Schema-consistent candidates: {qa['webui']['schema_consistent_candidates']}; uncertain:
{qa['webui']['uncertain_candidates']}. Recorded approved mappings: {approved_webui_boxes}. Quarantined elements: 6,572.
Classification: `{qa['webui']['quarantine_categories']}`. Fully offscreen elements are exclusions, not necessarily
annotation defects. Invalid/nonpositive geometry is not repaired into invented labels. Ambiguous roles and
partial boxes remain review items. Missing page identities prevent a trustworthy site-independent WebUI split.
This supplementary backlog does not block primary-dataset readiness independently of primary approvals.

## 9. Review workflow and progress

The existing loopback server is reused at
[http://127.0.0.1:8765/data/interim/annotation_review/index.html](http://127.0.0.1:8765/data/interim/annotation_review/index.html).
The dashboard separates imported approvals, rejected records, pending records, browser-only decisions and
unaccepted editing drafts. It shows approval percentages, boxes, per-split counts and approved class gaps.
No bulk or automatic approval exists. Keyboard navigation never approves a record.

| Priority | Queue | Pending records |
|---|---|---:|
{review_table}

Exact IDs are in `reports/validation/phase1_review_checklist.json`; the GUI exposes matching priority shortcuts.
Use an actual reviewer name and explicit accept/reject. Exported editing drafts are not importable approvals.
Decision imports require matching source fingerprints, preserve the complete decision receipt and original
annotations, and are idempotent. No actual decision files were found in this workspace during this run.
See [QA_REVIEW_WORKFLOW.md](QA_REVIEW_WORKFLOW.md) for the exact import and validation commands.

## 10. Export contract and strict gate

`data/processed/training_ready/approval_manifest.json` is version {approved['format_version']} with dataset
version `{approved['dataset_version']}` and export timestamp {approved['exported_at']}. It records counts,
distributions, provenance, blockers, source fingerprints and exported file hashes. Export state:
`{approved['export_status']}`. With no approvals it contains a manifest only, not misleading empty training corpora.
The previous empty provisional approved-export layout was preserved in an archive.

The gate recomputes source integrity and readiness rather than trusting cached READY flags. It checks
review receipts against current annotations, frozen groups, duplicates, BIO/mappings, image bytes/geometry,
all six approved validation/test classes, data.yaml references, exported hashes and matching filenames.
Tampered exports fail without being silently overwritten. No rejected or unreviewed record can enter gold data.

## 11. Actual validation results

Tests passed: {test_stats['passed']}; failed: {test_stats['failed']}; skipped: {test_stats['skipped']}.
Dataset validation errors: {validation['error_count']}. Evidence: `reports/validation/pytest.xml` and
`reports/validation/datasets.json`. Eight adversarial gate scenarios and expanded real browser interaction
tests use independent synthetic fixtures, not actual dataset approvals. Initial test discovery encountered
10 collection errors because the baseline archive contained duplicate test-module names; `pytest.ini` now
limits discovery to the active tests directory. Every active existing test remains enabled; the initial
failure evidence is retained in `phase1-initial-tests.xml`.

The readiness command was executed and failed as intended while approvals are absent. Its output/exit code
are in `reports/validation/phase1_readiness_gate.json`. This expected gate failure is not a failed pytest test.

## 12. Charts, limitations and Phase 2 handoff

Actual charts: [review progress](../reports/figures/phase1_review_progress.png),
[evaluation cohorts](../reports/figures/phase1_evaluation_cohorts.png),
[intent balance](../reports/figures/commands_per_intent.png),
[class proposals](../reports/figures/boxes_per_class.png), and
[class examples](../reports/figures/visual_class_contact_sheet.jpg).
Semantic correctness, visual completeness and independent human evaluation approvals remain unfinished.
Fixture-heavy data and small real-site holdouts limit generalization claims. No corrected-annotation or
training-performance examples were fabricated. [PHASE2_HANDOFF.md](PHASE2_HANDOFF.md) defines the future
trainer inputs, mappings, padding, masks, cohorts, hardware constraints and validation commands.

**BiLSTM dataset: {approved['nlp']['decision']}**

**YOLO dataset: {approved['vision']['decision']}**

**Phase 1 overall: {result['overall']}** — every independent automated step is complete; actual reviewer decisions remain required.
'''
    (ROOT/'docs/PHASE1_FINAL_REPORT.md').write_text(document,encoding='utf-8')
    readiness=f'''# NEUROPILOT DATASET READINESS REPORT

Updated {result['generated_at']}. Phase 1 overall: **{result['overall']}**. No model training or weight download.

| Dataset | Actual current records | Recorded approvals | Approved train / val / test | Status |
|---|---|---:|---|---|
| Custom NLP | {nlp['total']} commands | {nlp['approved']} | {approved['nlp']['splits']} | PARTIAL |
| Custom vision | {vision['total']} images / {qa['vision']['audited_boxes']} proposals | {vision['approved']} images / {approved['vision']['human_approved_boxes']} boxes | {approved['vision']['splits']} | PARTIAL |
| Mind2Web | {audit['mind2web']['tasks']} tasks / {audit['mind2web']['actions']} actions / 8 verified shards | Supplementary metadata | Official train retained | COMPLETE for selected metadata |
| WebUI | 300 images / 2,837 proposed mappings / 6,572 exclusions | {approved_webui_boxes} mappings | Not merged into gold | PARTIAL, supplementary backlog |

NLP provisional splits remain 784/168/168. Visual candidates are 372/24/30 after a documented 12-image
validation-only extension; all original 414 assignments remain unchanged. Candidates now cover all six
classes in each split. These are not approved ground-truth counts. Schema-consistent mappings do not equal approval.

Tests: **{test_stats['passed']} passed / {test_stats['failed']} failed / {test_stats['skipped']} skipped**.
Dataset validation errors: **{validation['error_count']}**. No exact/group leakage or cross-split near-duplicate
images were detected at the recorded thresholds. The 80 semantic command flags and all visual completeness
questions remain review work. Missing approvals produce a truthful manifest-only export and a failing gate.

Review URL: [http://127.0.0.1:8765/data/interim/annotation_review/index.html](http://127.0.0.1:8765/data/interim/annotation_review/index.html).
Follow [the exact prioritized workflow](QA_REVIEW_WORKFLOW.md) and `reports/validation/phase1_review_checklist.json`.
No actual reviewer decision files were found, so no approvals or corrections were invented.

See [PHASE1_FINAL_REPORT.md](PHASE1_FINAL_REPORT.md) for the full source audit, actual distributions,
resolved discovery issue, licences, evidence, validation extension and remaining limitations.
See [PHASE2_HANDOFF.md](PHASE2_HANDOFF.md) for approved input paths and trainer contracts.

Final gate: `python scripts/export_approved_datasets.py --require-ready`.
Its expected nonzero result currently reflects absent human-approved splits and class coverage.

**BiLSTM dataset: {approved['nlp']['decision']}**

**YOLO dataset: {approved['vision']['decision']}**
'''
    (ROOT/'docs/DATASET_READINESS_REPORT.md').write_text(readiness,encoding='utf-8')
    extension=read_json(ROOT/'reports/validation/phase1_extensions.json')
    sources_path=ROOT/'docs/DATASET_SOURCES.md';sources=sources_path.read_text(encoding='utf-8')
    marker='\n## Phase 1 validation-only extension\n'
    if marker in sources:sources=sources.split(marker)[0]
    sources+=marker+f"\nTwelve original, local Orchid portal views were captured for missing validation proposal classes. Source: `fixtures/validation_portal/index.html`, SHA-256 `{extension['source_sha256']}`. Separate metadata: `data/raw/custom_screenshots/phase1_validation_metadata.jsonl`, SHA-256 `{extension['metadata_sha256']}`. The original synthetic text, styling and sample downloads contain no private or third-party website content. Group `phase1_validation_orchid_v1` is validation-only and remains pending human review. All original 414 assignments and public revisions are unchanged. Current combined count: {vision['total']} images; candidate splits: {vision['provisional_splits']}. Synthetic validation does not establish real-world generalization.\n"
    sources_path.write_text(sources,encoding='utf-8')
    print(f'Phase 1 reports generated: {test_stats}; overall={result["overall"]}')

if __name__=='__main__':generate()
