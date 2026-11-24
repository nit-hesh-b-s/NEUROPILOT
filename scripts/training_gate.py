"""Fail-closed primary-dataset integrity checks, independent of approval counts."""
from collections import Counter,defaultdict
from pathlib import Path
import math
from PIL import Image
import yaml
import imagehash
from common import ROOT,INTENTS,SLOTS,CLASSES,read_json,read_jsonl,sha256,canonical
from prepare_nlp import bio
from download_webui import to_yolo
from review_support import fingerprint

def semantic_contract(row):
    allowed={'OPEN_WEBSITE':{'WEBSITE','URL','TARGET'},'SEARCH':{'QUERY','WEBSITE','URL'},
        'FIND_DOCUMENT':{'QUERY','FILE_NAME','WEBSITE','URL'},'DOWNLOAD_FILE':{'TARGET','FILE_NAME','URL','DESTINATION'},
        'NAVIGATE_BACK':set(),'SCROLL':{'DIRECTION','AMOUNT'},'OUT_OF_SCOPE':set()}
    required={'OPEN_WEBSITE':{'WEBSITE','URL','TARGET'},'SEARCH':{'QUERY'},'FIND_DOCUMENT':{'QUERY','FILE_NAME'},
              'DOWNLOAD_FILE':{'TARGET','FILE_NAME','URL'},'SCROLL':{'DIRECTION'}}
    types={s['type'] for s in row['slots']};intent=row['intent']
    if types-allowed[intent]:raise ValueError('Intent/slot contract mismatch')
    if intent in required and not types&required[intent]:raise ValueError('Missing required intent argument')
    for slot in row['slots']:
        value=slot['text'].casefold()
        if slot['type']=='DIRECTION' and value not in ['up','down','left','right','top','bottom']:raise ValueError('Direction outside annotation guide values')
        if slot['type']=='WEBSITE' and ('://' in value or '/' in value):raise ValueError('URL annotated as website name')

def source_integrity(commands,images,root=None,active_splits=None):
    root=root or ROOT;errors={'nlp':[],'vision':[]}
    frozen_path=root/'data/interim/qa_baseline/baseline.json'
    frozen=read_json(frozen_path) if frozen_path.exists() else {}
    current_pointer=root/'reports/validation/phase1_baseline_pointer.json'
    locked={}
    if current_pointer.exists():
        snapshot=read_json(read_json(current_pointer)['baseline_path'])
        locked=snapshot.get('split_registry',{})
    extension=root/'reports/validation/phase1_extensions.json'
    if extension.exists():
        ext=read_json(extension)
        for record_id,assignment in ext['record_assignments'].items():
            if record_id in locked.get('vision',{}) and locked['vision'][record_id]!=assignment:errors['vision'].append({'id':record_id,'error':'Extension attempts to override frozen assignment'})
        metadata=root/'data/raw/custom_screenshots/phase1_validation_metadata.jsonl'
        if not metadata.exists() or sha256(metadata)!=ext['metadata_sha256']:errors['vision'].append({'error':'Validation extension metadata checksum mismatch'})
        if not(root/ext['source']).exists() or sha256(root/ext['source'])!=ext['source_sha256']:errors['vision'].append({'error':'Validation extension source changed'})
        locked={**locked,'vision':{**locked.get('vision',{}),**ext['record_assignments']}}
    for kind,rows in [('nlp',commands),('vision',images)]:
        seen=set();groups=defaultdict(set);texts={};image_fingerprints=[]
        for row in rows:
            record_id=row.get('id')
            try:
                if not record_id or record_id in seen:raise ValueError('Missing or duplicate ID')
                seen.add(record_id)
                if row.get('split') not in ['train','val','test']:raise ValueError('Unsupported split')
                if not row.get('group_id'):raise ValueError('Missing split-group identity')
                groups[row['group_id']].add(row['split'])
                original=frozen.get('command_splits' if kind=='nlp' else 'vision_splits',{}).get(record_id)
                original=locked.get(kind,{}).get(record_id,original)
                if original and {'split':row['split'],'group_id':row['group_id']}!=original:raise ValueError('Frozen split/group was changed')
                if active_splits is not None and row['split'] not in active_splits:continue
                if kind=='nlp':
                    if row.get('review_status')!='rejected':
                        bio(row);semantic_contract(row);key=canonical(row['text'])
                        if key in texts:raise ValueError(f'Duplicate command text with {texts[key]}')
                        texts[key]=record_id
                else:
                    if row.get('source_dataset')=='WebUI' or row.get('source_type') not in ['local_fixture','external_website']:raise ValueError('Supplementary/unknown source in primary image dataset')
                    path=(root/row['image_path']).resolve()
                    if root.resolve() not in path.parents:raise ValueError('Image path escapes workspace')
                    with Image.open(path) as image:
                        image.load()
                        if image.size!=(row['width'],row['height']):raise ValueError('Image dimensions differ from metadata')
                        image_fingerprints.append((record_id,row['split'],int(str(imagehash.phash(image)),16)))
                    if row.get('image_sha256') and sha256(path)!=row['image_sha256']:raise ValueError('Image checksum differs from source metadata')
                    if row.get('review_status')!='rejected':
                        boxes=set()
                        for a in row['annotations']:
                            if a.get('review_status')=='rejected':continue
                            if type(a['class_id']) is not int or a['class_id'] not in range(6):raise ValueError('Unsupported visual class')
                            to_yolo(a['bbox_xyxy'],row['width'],row['height'])
                            key=(a['class_id'],*a['bbox_xyxy'])
                            if key in boxes:raise ValueError('Duplicate class/geometry annotation')
                            boxes.add(key)
            except Exception as exc:errors[kind].append({'id':record_id,'error':str(exc)})
        for group,splits in groups.items():
            if len(splits)>1:errors[kind].append({'group_id':group,'error':'Group appears in multiple splits'})
        expected=set(frozen.get('command_splits' if kind=='nlp' else 'vision_splits',{}))|set(locked.get(kind,{}))
        if expected-seen:errors[kind].append({'missing_ids':sorted(expected-seen),'error':'Frozen source records silently missing'})
        if kind=='vision':
            for i,(record_id,split,digest) in enumerate(image_fingerprints):
                for other,other_split,other_digest in image_fingerprints[i+1:]:
                    if split!=other_split and (digest^other_digest).bit_count()<=4:errors[kind].append({'ids':[record_id,other],'error':'Cross-split near-duplicate screenshots'})
    return errors

def verify_artifacts(target,manifest):
    target=Path(target);errors=[];expected=manifest.get('exported_file_hashes',{})
    actual={p.relative_to(target).as_posix():p for p in target.rglob('*') if p.is_file() and p.name!='approval_manifest.json'}
    if set(actual)!=set(expected):errors.append('Exported file inventory differs from manifest')
    for relative,digest in expected.items():
        if relative not in actual or sha256(actual[relative])!=digest:errors.append(f'Exported hash mismatch: {relative}')
    for kind in ['nlp','vision']:
        for split in ['train','val','test']:
            expected_count=manifest[kind]['splits'].get(split,0)
            if kind=='nlp':
                rows=read_jsonl(target/f'nlp/{split}.jsonl')
                if len(rows)!=expected_count:errors.append(f'NLP count mismatch: {split}')
                for row in rows:
                    try:
                        for key,value in bio(row).items():
                            if row[key]!=value:raise ValueError('BIO fields differ from original spans')
                        if row['split']!=split:raise ValueError('Split field differs from file')
                    except Exception as exc:errors.append(f'NLP artifact {row.get("id")}: {exc}')
            else:
                images=list((target/f'vision/images/{split}').glob('*.png'));labels=list((target/f'vision/labels/{split}').glob('*.txt'))
                if len(images)!=expected_count or {p.stem for p in images}!={p.stem for p in labels}:errors.append(f'Vision image/label mismatch: {split}')
                for image_path in images:
                    try:
                        with Image.open(image_path) as image:image.verify()
                        for line in (target/f'vision/labels/{split}/{image_path.stem}.txt').read_text().splitlines():
                            fields=line.split()
                            if len(fields)!=5 or int(fields[0]) not in range(6):raise ValueError('Malformed YOLO fields')
                            x,y,w,h=map(float,fields[1:])
                            if not all(math.isfinite(v) for v in [x,y,w,h]) or not(0<=x<=1 and 0<=y<=1 and 0<w<=1 and 0<h<=1):raise ValueError('Invalid YOLO coordinate')
                            if min(x-w/2,y-h/2)<-1e-7 or max(x+w/2,y+h/2)>1+1e-7:raise ValueError('YOLO box crosses boundary')
                    except Exception as exc:errors.append(f'Vision artifact {image_path.stem}: {exc}')
    if manifest['nlp']['human_approved']:
        try:vocabulary=read_json(target/'nlp/vocabulary.json');intent_map=read_json(target/'nlp/intent_to_id.json');slot_map=read_json(target/'nlp/slot_to_id.json')
        except Exception as exc:return errors+[f'Missing/malformed NLP mapping files: {exc}']
        train=read_jsonl(target/'nlp/train.jsonl');tokens={t.casefold() for r in train for t in r['tokens']}
        if vocabulary.get('<PAD>')!=0 or vocabulary.get('<UNK>')!=1 or set(vocabulary)-{'<PAD>','<UNK>'}!=tokens:errors.append('Vocabulary differs from training-only tokens or reserved IDs')
        if any(type(i) is not int for i in vocabulary.values()) or set(vocabulary.values())!=set(range(len(vocabulary))):errors.append('Vocabulary IDs are not unique contiguous integers')
        if intent_map!={name:i for i,name in enumerate(INTENTS)}:errors.append('Intent mapping differs from schema')
        if slot_map!={name:i for i,name in enumerate(['O']+[f'{p}-{s}' for s in SLOTS for p in ['B','I']])}:errors.append('BIO mapping differs from schema')
        for split in ['train','val','test']:
            for row in read_jsonl(target/f'nlp/{split}.jsonl'):
                if row['token_ids']!=[vocabulary.get(t.casefold(),1) for t in row['tokens']] or row['intent_id']!=intent_map[row['intent']] or row['slot_ids']!=[slot_map[t] for t in row['bio_tags']]:errors.append(f'Training IDs inconsistent: {row["id"]}')
    if manifest['vision']['human_approved_images']:
        try:config=yaml.safe_load((target/'vision/data.yaml').read_text())
        except Exception as exc:return errors+[f'Missing/malformed YOLO configuration: {exc}']
        if Path(config['path']).resolve()!=(target/'vision').resolve() or config.get('names')!=dict(enumerate(CLASSES)):errors.append('data.yaml path/classes differ')
        if any(config.get(s)!=f'images/{s}' for s in ['train','val','test']):errors.append('data.yaml split references differ')
    return errors
