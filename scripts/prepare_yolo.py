"""Export reviewed labels, plus verified fixture development labels. Hold gold test."""
import shutil
import json
from datetime import datetime,timezone
from collections import Counter
import yaml
from common import ROOT, CLASSES, read_jsonl, write_json, write_jsonl,sha256
from download_webui import to_yolo

def approved(row):
    if row['review_status']=='rejected': return False
    if row['review_status']=='reviewed':
        from review_support import recorded_approval
        return recorded_approval(row)
    return (row['split']=='train' and row['source_type']=='local_fixture' and bool(row['annotations'])
            and all(a.get('reliability_status')=='fixture_verified' for a in row['annotations']))

def main():
    reviewed=ROOT/'data/interim/annotation_review/reviewed.jsonl'
    from review_support import visual_source
    rows=visual_source(ROOT)
    output=ROOT/'data/processed/vision'; included=[];held=[];classes=Counter();plans=[]
    for row in rows:
        if row['review_status']=='rejected' or not approved(row): held.append(row);continue
        labels=[]
        for a in row['annotations']:
            if a.get('review_status')=='rejected': continue
            cls=a['class_id']
            if cls not in range(6): raise ValueError('Unsupported class')
            box=to_yolo(a['bbox_xyxy'],row['width'],row['height'])
            labels.append(str(cls)+' '+' '.join(f'{v:.8f}' for v in box));classes[CLASSES[cls]]+=1
        text='\n'.join(labels)+('\n' if labels else '')
        plans.append((row,text))
        included.append({**row,'empty_labels_valid':not labels and row['review_status']=='reviewed',
                         'export_basis':'human_reviewed' if row['review_status']=='reviewed' else 'fixture_verified_development_only'})
    previous=output/'provenance.jsonl'
    generated_files=list((output/'images').rglob('*.png'))+list((output/'labels').rglob('*.txt'))
    if generated_files and not previous.exists():raise FileExistsError('Untracked existing export preserved; inspect before replacing')
    changed=previous.exists() and read_jsonl(previous)!=included
    if not changed:
        for row,text in plans:
            target=output/f'labels/{row["split"]}/{row["id"]}.txt'
            image=output/f'images/{row["split"]}/{row["id"]}.png'
            if (target.exists() and target.read_text()!=text) or (image.exists() and sha256(image)!=sha256(ROOT/row['image_path'])):
                changed=True;break
    if changed:
        archive=ROOT/'data/interim/yolo_exports'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        # Resolve both paths before moving any directory on Windows; preserve old annotations.
        if ROOT.resolve() not in output.resolve().parents or ROOT.resolve() not in archive.resolve().parents:
            raise ValueError('Export/archive paths must remain inside workspace')
        archive.parent.mkdir(parents=True,exist_ok=True);output.rename(archive)
        print(f'Preserved previous export: {archive}')
    for split in ['train','val','test']:
        (output/f'images/{split}').mkdir(parents=True,exist_ok=True)
        (output/f'labels/{split}').mkdir(parents=True,exist_ok=True)
    for row,text in plans:
        target=output/f'labels/{row["split"]}/{row["id"]}.txt';target.write_text(text,encoding='utf-8')
        image=output/f'images/{row["split"]}/{row["id"]}.png'
        if not image.exists():shutil.copy2(ROOT/row['image_path'],image)
    (output/'data.yaml').write_text(yaml.safe_dump({'path':output.as_posix(),'train':'images/train',
        'val':'images/val','test':'images/test','names':dict(enumerate(CLASSES))},sort_keys=False),encoding='utf-8')
    write_jsonl(output/'provenance.jsonl',included)
    write_jsonl(ROOT/'data/interim/annotation_review/held_for_review.jsonl',held)
    write_json(ROOT/'reports/statistics/yolo_export.json',{'images':len(included),
        'splits':dict(Counter(r['split'] for r in included)),'classes':dict(classes),'held_images':len(held),
        'gold_test_ready':any(r['split']=='test' for r in included)})
    print(f'Exported {len(included)} development images; held {len(held)} images. Gold test requires review.')

if __name__=='__main__':main()
