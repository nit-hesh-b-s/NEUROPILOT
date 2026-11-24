"""Validate real artifacts independently and report all errors without hiding review debt."""
from collections import Counter,defaultdict
from pathlib import Path
import math
from PIL import Image
import imagehash
from common import ROOT,CLASSES,read_jsonl,read_json,write_json,canonical,sha256
from prepare_nlp import bio
from download_webui import to_yolo

def validate_image_label(image_path,label_path):
    errors=[]
    try:
        with Image.open(image_path) as image: image.verify()
    except Exception as exc: return [f'Image cannot be opened: {exc}']
    if not Path(label_path).exists():return ['Missing label file']
    for number,line in enumerate(Path(label_path).read_text().splitlines(),1):
        if not line.strip():continue
        try:
            fields=line.split()
            if len(fields)!=5:raise ValueError('Expected five YOLO fields')
            cls=int(fields[0]);x,y,w,h=map(float,fields[1:])
            if cls not in range(6):raise ValueError('Unsupported class')
            if not all(math.isfinite(v) for v in [x,y,w,h]):raise ValueError('Non-finite coordinate')
            if not (0<=x<=1 and 0<=y<=1 and 0<w<=1 and 0<h<=1):raise ValueError('Normalized limits')
            if min(x-w/2,y-h/2)<-1e-7 or max(x+w/2,y+h/2)>1+1e-7:raise ValueError('Box crosses image boundary')
        except (ValueError,TypeError) as exc:errors.append(f'Line {number}: {exc}')
    return errors

def main():
    errors=[];language=[]
    for split in ['train','val','test']:
        for row in read_jsonl(ROOT/f'data/processed/nlp/{split}.jsonl'):
            try:
                result=bio(row)
                for key in result:
                    if result[key]!=row[key]:raise ValueError(f'BIO mismatch: {key}')
                if row['split']!=split:raise ValueError('Split field mismatch')
            except Exception as exc:errors.append({'dataset':'nlp','id':row.get('id'),'error':str(exc)})
            language.append(row)
    ids=Counter(r['id'] for r in language);duplicates=[k for k,v in ids.items() if v>1]
    texts=Counter(canonical(r['text']) for r in language)
    duplicate_commands=sum(v-1 for v in texts.values() if v>1)
    groups=defaultdict(set)
    for row in language:groups[row['group_id']].add(row['split'])
    leakage={k:sorted(v) for k,v in groups.items() if len(v)>1}
    if duplicates or duplicate_commands or leakage:errors.append({'dataset':'nlp','error':'Duplicate IDs/text or group leakage'})
    vocabulary=read_json(ROOT/'data/processed/nlp/vocabulary.json')
    train_tokens={t.casefold() for r in language if r['split']=='train' for t in r['tokens']}
    if set(vocabulary)-{'<PAD>','<UNK>'} != train_tokens:errors.append({'dataset':'nlp','error':'Vocabulary not fitted only on training'})
    source=ROOT/'data/interim/annotation_review/reviewed.jsonl'
    if not source.exists():source=ROOT/'data/interim/annotation_review/proposals.jsonl'
    from review_support import visual_source
    rows=visual_source();hashes=defaultdict(list);perceptual=[];family_splits=defaultdict(set)
    counts=Counter();class_counts=Counter();dimensions=Counter();review=Counter();types=Counter()
    for row in rows:
        path=ROOT/row['image_path']
        try:
            with Image.open(path) as image:
                image.load()
                if image.size!=(row['width'],row['height']):raise ValueError('Image metadata dimensions mismatch')
                perceptual.append((row['id'],row['split'],imagehash.phash(image)))
            digest=sha256(path)
            if digest!=row['image_sha256']:raise ValueError('Image checksum mismatch')
            hashes[digest].append(row['id'])
            for annotation in row['annotations']:
                if annotation['class_id'] not in range(6):raise ValueError('Invalid class')
                to_yolo(annotation['bbox_xyxy'],row['width'],row['height'])
                class_counts[CLASSES[annotation['class_id']]]+=1
        except Exception as exc:errors.append({'dataset':'vision_raw','id':row['id'],'error':str(exc)})
        counts[row['split']]+=1;review[row['review_status']]+=1;types[row['source_type']]+=1
        dimensions[f'{row["width"]}x{row["height"]}']+=1
        family_splits[row.get('group_id',row['page_family'])].add(row['split'])
    exact=[v for v in hashes.values() if len(v)>1]
    near=[]
    for i,(image_id,split,digest) in enumerate(perceptual):
        for other,other_split,other_hash in perceptual[i+1:]:
            distance=digest-other_hash
            if distance<=4:near.append({'left':image_id,'right':other,'phash_distance':distance,'cross_split':split!=other_split})
    write_json(ROOT/'reports/validation/near_duplicate_images.json',near)
    export_counts=Counter();missing_labels=[];orphan_labels=[]
    provenance=read_jsonl(ROOT/'data/processed/vision/provenance.jsonl')
    expected={(r['split'],r['id']):r for r in provenance};found=set()
    for split in ['train','val','test']:
        folder=ROOT/f'data/processed/vision/images/{split}'
        for image_path in folder.glob('*.png'):
            key=(split,image_path.stem);found.add(key)
            label=ROOT/f'data/processed/vision/labels/{split}/{image_path.stem}.txt'
            issues=validate_image_label(image_path,label)
            if key not in expected:issues.append('Exported image absent from provenance')
            else:
                if sha256(image_path)!=expected[key]['image_sha256']:issues.append('Exported image checksum mismatch')
                if label.exists() and not label.read_text().strip() and not expected[key].get('empty_labels_valid'):
                    issues.append('Empty labels lack explicit reviewed approval')
            if not label.exists():missing_labels.append(image_path.stem)
            if issues:errors.append({'dataset':'yolo','id':image_path.stem,'error':issues})
            export_counts[split]+=1
        for label in (ROOT/f'data/processed/vision/labels/{split}').glob('*.txt'):
            if not (folder/f'{label.stem}.png').exists():orphan_labels.append(str(label))
    visual_leakage={k:list(v) for k,v in family_splits.items() if len(v)>1}
    if set(expected)!=found:errors.append({'dataset':'yolo','error':'Export/provenance image-set mismatch'})
    if visual_leakage or any(r['cross_split'] for r in near):errors.append({'dataset':'vision','error':'Group or near-duplicate split leakage'})
    if orphan_labels:errors.append({'dataset':'yolo','error':'Orphan labels','paths':orphan_labels})
    manifest=read_json(ROOT/'data/interim/download_manifests/files.json')
    for row in manifest.values():
        if row['status']=='complete':
            path=ROOT/row['path']
            if not path.exists() or sha256(path)!=row['sha256']:
                errors.append({'dataset':'downloads','path':row['path'],'error':'Missing file/checksum mismatch'})
    webui=read_jsonl(ROOT/'data/processed/webui/annotations.jsonl')
    for row in webui:
        try:
            with Image.open(ROOT/f'data/processed/webui/images/{row["id"]}.png') as image:image.verify()
            for a in row['annotations']:to_yolo(a['bbox_xyxy'],row['width'],row['height'])
        except Exception as exc:errors.append({'dataset':'webui','id':row['id'],'error':str(exc)})
    tasks=read_jsonl(ROOT/'data/processed/mind2web/tasks.jsonl');actions=read_jsonl(ROOT/'data/processed/mind2web/actions.jsonl')
    if len({r['task_id'] for r in tasks})!=len(tasks):errors.append({'dataset':'mind2web','error':'Duplicate task IDs'})
    if [a for t in tasks for a in t['actions']]!=actions:errors.append({'dataset':'mind2web','error':'Action order/output mismatch'})
    approved_root=ROOT/'data/processed/training_ready';approved_counts={'nlp':{},'vision':{}}
    if (approved_root/'approval_manifest.json').exists():
        from audit_dataset_quality import recorded_approval
        manifest_approved=read_json(approved_root/'approval_manifest.json')
        from training_gate import verify_artifacts
        if manifest_approved.get('format_version')==2:
            errors.extend({'dataset':'approved_exports','error':problem} for problem in verify_artifacts(approved_root,manifest_approved))
        for split in ['train','val','test']:
            records=read_jsonl(approved_root/f'nlp/{split}.jsonl');approved_counts['nlp'][split]=len(records)
            if len(records)!=manifest_approved['nlp']['splits'].get(split,0):errors.append({'dataset':'approved_nlp','error':'Manifest/count mismatch'})
            for row in records:
                try:
                    if not recorded_approval(row):raise ValueError('Unapproved record in training export')
                    if row['split']!=split:raise ValueError('Approved split mismatch')
                    for key,value in bio(row).items():
                        if row[key]!=value:raise ValueError('Approved BIO mismatch')
                except Exception as exc:errors.append({'dataset':'approved_nlp','id':row['id'],'error':str(exc)})
            images=list((approved_root/f'vision/images/{split}').glob('*.png'));approved_counts['vision'][split]=len(images)
            if len(images)!=manifest_approved['vision']['splits'].get(split,0):errors.append({'dataset':'approved_vision','error':'Manifest/count mismatch'})
            for image in images:
                issues=validate_image_label(image,approved_root/f'vision/labels/{split}/{image.stem}.txt')
                if issues:errors.append({'dataset':'approved_vision','id':image.stem,'error':issues})
            if {p.stem for p in images}!={p.stem for p in (approved_root/f'vision/labels/{split}').glob('*.txt')}:
                errors.append({'dataset':'approved_vision','error':'Image/label filename mismatch'})
    stats={'errors':errors,'error_count':len(errors),'nlp':{'records':len(language),'duplicates':duplicate_commands,
        'duplicate_ids':duplicates,'group_leakage':leakage,'out_of_scope':sum(r['intent']=='OUT_OF_SCOPE' for r in language)},
        'vision':{'screenshots':len(rows),'source_types':dict(types),'families':dict(Counter(r['page_family'] for r in rows)),
                  'planned_splits':dict(counts),'exported_splits':dict(export_counts),'classes':dict(class_counts),
                  'review_status':dict(review),'dimensions':dict(dimensions),'exact_duplicate_groups':exact,
                  'near_duplicate_pairs':len(near),'cross_split_near_duplicates':sum(r['cross_split'] for r in near),
                  'group_leakage':visual_leakage,'missing_labels':missing_labels,'orphan_labels':orphan_labels},
        'public':{'mind2web_tasks':len(tasks),'mind2web_actions':len(actions),'webui_images':len(webui)},
        'approved_exports':approved_counts}
    write_json(ROOT/'reports/validation/datasets.json',stats)
    print(f'Validated {len(language)} commands, {len(rows)} custom screenshots, {len(tasks)} Mind2Web tasks, {len(webui)} WebUI images; errors={len(errors)}')
    if errors:raise SystemExit(1)

if __name__=='__main__':main()
