"""Independently inspect local Phase 1 files and pinned raw/processed provenance; no downloads."""
from collections import Counter,defaultdict
from pathlib import Path
import hashlib
import io
import platform
import shutil
import sys
import pyarrow.parquet as pq
from PIL import Image
from common import ROOT,read_json,read_jsonl,write_json,sha256,utcnow
from review_support import command_source,visual_source
from download_mind2web import convert_task

def folder_info(path):
    files=[p for p in path.rglob('*') if p.is_file()]
    return {'files':len(files),'bytes':sum(p.stat().st_size for p in files)}

def main():
    pointer=read_json(ROOT/'reports/validation/phase1_baseline_pointer.json')
    baseline=read_json(pointer['baseline_path']);errors=[]
    manifest=read_json(ROOT/'data/interim/download_manifests/files.json')
    verified=[]
    for entry in manifest.values():
        path=ROOT/entry['path']
        ok=entry.get('status')=='complete' and path.is_file() and sha256(path)==entry.get('sha256') and path.stat().st_size==entry.get('size')
        verified.append({'path':entry['path'],'size':entry.get('size'),'sha256':entry.get('sha256'),'verified':ok,'source_url':entry['url']})
        if not ok:errors.append({'dataset':'manifest','path':entry['path'],'error':'Incomplete, missing, size or hash mismatch'})
    commands=command_source();images=visual_source();web=read_jsonl(ROOT/'data/processed/webui/annotations.jsonl')
    tasks=read_jsonl(ROOT/'data/processed/mind2web/tasks.jsonl');actions=read_jsonl(ROOT/'data/processed/mind2web/actions.jsonl')
    task_lookup={r['task_id']:r for r in tasks};raw_tasks={};raw_errors=[]
    conversion=read_json(ROOT/'data/interim/download_manifests/source_snapshots/Mind2Web/conversion.json')['sha']
    for path in sorted((ROOT/'data/raw/mind2web').glob('*.parquet')):
        columns=['website','domain','subdomain','annotation_id','confirmed_task','action_reprs',
                 'actions.list.element.action_uid','actions.list.element.operation','actions.list.element.pos_candidates']
        for row in pq.ParquetFile(path).read(columns=columns).to_pylist():
            try:
                converted=convert_task(row,conversion,path.name)
                if converted['task_id'] in raw_tasks:raise ValueError('Duplicate raw task ID')
                raw_tasks[converted['task_id']]=converted
                if task_lookup.get(converted['task_id'])!=converted:raise ValueError('Raw/processed task metadata or action sequence mismatch')
            except Exception as exc:raw_errors.append({'file':path.name,'id':row.get('annotation_id'),'error':str(exc)})
    if set(raw_tasks)!=set(task_lookup):raw_errors.append({'error':'Raw/processed task ID set differs'})
    if [a for task in tasks for a in task['actions']]!=actions:raw_errors.append({'error':'Flattened action order mismatch'})
    errors.extend({'dataset':'mind2web',**r} for r in raw_errors)
    selected_by_file=defaultdict(dict)
    for row in web:selected_by_file[row['source_file']][row['source_row_index']]=row
    web_errors=[];source_rows_verified=0
    for filename,selection in selected_by_file.items():
        offset=0
        for batch in pq.ParquetFile(ROOT/'data/raw/webui'/filename).iter_batches(batch_size=64,columns=['image','key_name','labels','borderBoxes']):
            for local_index,source in enumerate(batch.to_pylist()):
                index=offset+local_index
                if index not in selection:continue
                row=selection[index]
                try:
                    if source['key_name']!=row['key_name']:raise ValueError('Viewport identifier mismatch')
                    with Image.open(io.BytesIO(source['image']['bytes'])) as original:
                        original=original.convert('RGB');digest=hashlib.sha256(original.tobytes()).hexdigest()
                    with Image.open(ROOT/f'data/processed/webui/images/{row["id"]}.png') as selected:
                        selected=selected.convert('RGB')
                        if selected.size!=original.size or hashlib.sha256(selected.tobytes()).hexdigest()!=digest:raise ValueError('Selected image differs from raw row')
                    if digest!=row['image_sha256']:raise ValueError('Decoded source image hash mismatch')
                    if len(source['labels'])!=row['original_element_count']:raise ValueError('Original element count mismatch')
                    for annotation in row['annotations']:
                        si=annotation['source_index']
                        if annotation['original_labels']!=source['labels'][si] or annotation['original_box']!=source['borderBoxes'][si]:raise ValueError('Mapping source provenance differs')
                    source_rows_verified+=1
                except Exception as exc:web_errors.append({'id':row['id'],'error':str(exc)})
            offset+=batch.num_rows
    errors.extend({'dataset':'webui',**r} for r in web_errors)
    frozen=read_json(ROOT/'data/interim/qa_baseline/baseline.json')
    command_changes=[r['id'] for r in commands if r['id'] in frozen['command_splits'] and
        {'split':r['split'],'group_id':r['group_id']}!=frozen['command_splits'][r['id']]]
    image_changes=[r['id'] for r in images if r['id'] in frozen['vision_splits'] and
        {'split':r['split'],'group_id':r.get('group_id')}!=frozen['vision_splits'][r['id']]]
    if command_changes or image_changes:errors.append({'dataset':'splits','commands':command_changes,'images':image_changes})
    raw_changes=[p for p,d in baseline['hashes'].items() if p.startswith(('data/raw/','data/interim/download_manifests/')) and (not (ROOT/p).exists() or sha256(ROOT/p)!=d)]
    if raw_changes:errors.append({'dataset':'preservation','changed_paths':raw_changes})
    disagreements=[]
    capture=read_json(ROOT/'reports/statistics/capture.json')
    if capture.get('images')!=len(images):disagreements.append({'field':'reports/statistics/capture.json.images','reported':capture.get('images'),'current':len(images),
        'explanation':'Historical main collector counter excludes separately stored held-out/validation extension metadata; current review source merges them.'})
    prior={'commands':1120,'images':414,'mind2web_tasks':1009,'mind2web_actions':7775,'webui_images':300,'webui_boxes':2837}
    actual={'commands':len(commands),'images':len(images),'mind2web_tasks':len(tasks),'mind2web_actions':len(actions),'webui_images':len(web),'webui_boxes':sum(len(r['annotations']) for r in web)}
    for key,value in actual.items():
        if value!=prior[key]:disagreements.append({'field':key,'previous_phase_baseline':prior[key],'current':value,'explanation':'See documented extension metadata/review exclusions; no frozen record was reassigned.'})
    from prepare_nlp import bio
    malformed_commands=[]
    for row in commands:
        try:bio(row)
        except Exception as exc:malformed_commands.append({'id':row['id'],'error':str(exc)})
    result={'audited_at':utcnow(),'baseline_path':pointer['baseline_path'],'environment':{'python':sys.version,'executable':sys.executable,
        'os':platform.platform(),'free_disk_bytes':shutil.disk_usage(ROOT).free},'repository':{'git_status_at_start':baseline['git_status'],'has_commits':baseline['git_has_commits']},
        'project_reports_found':baseline['project_reports'],'required_directories':{p:(ROOT/p).is_dir() for p in ['data/raw','data/interim','data/processed','configs','scripts','tests','reports','docs']},
        'actual_counts':actual,'dataset_storage':{p:folder_info(ROOT/p) for p in ['data/raw/custom_commands','data/raw/custom_screenshots','data/raw/mind2web','data/raw/webui','data/processed/nlp','data/processed/vision','data/processed/mind2web','data/processed/webui']},
        'manifest_files':verified,'mind2web':{'raw_shards':len(list((ROOT/'data/raw/mind2web').glob('*.parquet'))),'raw_tasks_verified':len(raw_tasks),'tasks':len(tasks),'actions':len(actions),
            'revision':read_json(ROOT/'data/interim/download_manifests/source_snapshots/Mind2Web/info.json')['sha'],'conversion_revision':conversion,'errors':raw_errors,'source_splits':dict(Counter(r['source_split'] for r in tasks))},
        'webui':{'images':len(web),'mapped_boxes':actual['webui_boxes'],'raw_source_rows_verified':source_rows_verified,'quarantined':len(read_jsonl(ROOT/'data/processed/webui/mapping_review.jsonl')),
            'revision':read_json(ROOT/'data/interim/download_manifests/source_snapshots/webui-7k-elements/info.json')['sha'],'errors':web_errors},
        'split_assignments':{'nlp':dict(Counter(r['split'] for r in commands)),'vision':dict(Counter(r['split'] for r in images))},
        'review_status':{'nlp':dict(Counter(r['review_status'] for r in commands)),'vision':dict(Counter(r['review_status'] for r in images))},
        'review_files':{p.name:sha256(p) for p in (ROOT/'data/interim/annotation_review').glob('*reviewed.jsonl')},
        'datasets':{'custom_commands':{'source':'local controlled templates','revision':'seed-20261112','parsed_records':len(commands),'malformed_records':malformed_commands,
            'raw_sha256':sha256(ROOT/'data/raw/custom_commands/commands.jsonl'),'splits':dict(Counter(r['split'] for r in commands)),'review_status':dict(Counter(r['review_status'] for r in commands))},
            'custom_screenshots':{'source':'local fixtures and allowlisted public documentation pages','parsed_records':len(images),'images':len(images),'proposed_boxes':sum(len(r['annotations']) for r in images),
                'source_groups':len({r['group_id'] for r in images}),'splits':dict(Counter(r['split'] for r in images)),'review_status':dict(Counter(r['review_status'] for r in images)),
                'geometry_readability_and_duplicate_report':'reports/validation/datasets.json'},
            'mind2web':{'parsed_records':len(tasks),'actions':len(actions),'malformed_records':raw_errors,'processing_status':'COMPLETE for selected official training metadata'},
            'webui':{'parsed_records':len(web),'mappings':actual['webui_boxes'],'malformed_selected_records':web_errors,'quarantined_elements':len(read_jsonl(ROOT/'data/processed/webui/mapping_review.jsonl')),'processing_status':'Validated supplementary subset; mappings pending review'}},
        'discrepancies_explained':disagreements,'changed_original_raw_or_manifest_files':raw_changes,'errors':errors,'error_count':len(errors)}
    write_json(ROOT/'reports/validation/phase1_workspace_audit.json',result)
    print(f'Workspace audit: {actual}; raw tasks verified={len(raw_tasks)}, WebUI source rows verified={source_rows_verified}; errors={len(errors)}')
    if errors:raise SystemExit(1)

if __name__=='__main__':main()
