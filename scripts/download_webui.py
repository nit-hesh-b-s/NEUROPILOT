"""WebUI acquisition is gated on explicit acceptance of official custom terms.

No WebUI examples are used by the unit tests. Tests use independent synthetic geometry.
"""
import argparse
import io
from pathlib import Path
from collections import Counter
import pyarrow.parquet as pq
from PIL import Image, ImageDraw
from common import ROOT, CLASSES, read_json, write_json, write_jsonl, download

def map_labels(labels):
    labels = {str(x).casefold() for x in labels}
    # The released tags identify generic accessibility roles, not download semantics.
    for original, target in [('tab','TAB'),('searchbox','SEARCH_INPUT'),
                             ('button','BUTTON'),('link','LINK')]:
        if original in labels: return CLASSES.index(target)
    return None

NON_ACTIONABLE = {'statictext','inlinetextbox','linebreak','img','image','heading','paragraph',
                  'generic','none','list','listitem','listmarker','rootwebarea','section',
                  'separator','caption','table','row','cell','columnheader','rowheader','text'}

def coordinate_scale(key_name):
    # Official ui_datasets.py DEVICE_SCALE at a66277390db23f9c8baaa21d8189ab499339db7c.
    profile=key_name.split('_')[0]
    scales={'default':1,'iPad-Mini':2,'iPad-Pro':2,'iPhone-13 Pro':3,'iPhone-SE':3}
    if profile not in scales:raise ValueError(f'Unknown coordinate scale: {key_name}')
    return scales[profile]

def to_yolo(box,width,height):
    if len(box) != 4: raise ValueError('Expected x1,y1,x2,y2')
    x1,y1,x2,y2 = map(float,box)
    import math
    if not all(math.isfinite(x) for x in [x1,y1,x2,y2,width,height]): raise ValueError('Non-finite box')
    if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height): raise ValueError('Box outside image or empty')
    return [(x1+x2)/(2*width),(y1+y2)/(2*height),(x2-x1)/width,(y2-y1)/height]

def convert_record(row, image_id, revision):
    image_data = row['image']['bytes']
    image = Image.open(io.BytesIO(image_data)).convert('RGB')
    width,height = image.size
    labels,boxes = row['labels'],row['borderBoxes']
    scale=coordinate_scale(row['key_name'])
    if len(labels) != len(boxes): raise ValueError('WebUI labels/boxes mismatch')
    annotations, review = [], []
    ignored=0; duplicates=0; seen_boxes={}
    for index,(label,source_box) in enumerate(zip(labels,boxes)):
        box=[float(v)*scale for v in source_box]
        cls = map_labels(label)
        provenance = {'source_dataset':'WebUI','source_revision':revision,'source_index':index,
                      'original_labels':label,'original_box':source_box,'box_type':'borderBoxes',
                      'coordinate_scale':scale,
                      'review_status':'needs_review'}
        if cls is None:
            if {str(x).casefold() for x in label} <= NON_ACTIONABLE:
                ignored+=1;continue
            review.append({**provenance,'reason':'No confident class mapping'}); continue
        try: yolo = to_yolo(box,width,height)
        except ValueError as exc:
            review.append({**provenance,'reason':str(exc)}); continue
        key=(cls,*box)
        if key in seen_boxes:
            annotations[seen_boxes[key]].setdefault('duplicate_source_indices',[]).append(index)
            duplicates+=1;continue
        seen_boxes[key]=len(annotations)
        annotations.append({**provenance,'class_id':cls,'bbox_xyxy':box,'yolo':yolo,
                            'annotation_source':'automatically_mapped'})
    return image, {'id':image_id,'key_name':row['key_name'],'width':width,'height':height,
                   'source_revision':revision,'source_dataset':'WebUI','source_split':'train',
                   'source_page_id':None,'grouping_warning':'Subset omits page identity; row is NOT a unique website',
                   'annotations':annotations,'review_status':'needs_review',
                   'original_element_count':len(labels),'ignored_non_actionable':ignored,
                   'duplicate_mapped_boxes_removed':duplicates},review

def main():
    p=argparse.ArgumentParser(); p.add_argument('--accept-webui-terms',action='store_true')
    p.add_argument('--limit',type=int,default=300); args=p.parse_args()
    if not args.accept_webui_terms:
        raise SystemExit('BLOCKED: read docs/WEBUI_COPYRIGHT.txt and explicitly accept terms before downloading.')
    (ROOT/'data/processed/webui/images').mkdir(parents=True,exist_ok=True)
    (ROOT/'data/processed/webui/preview').mkdir(parents=True,exist_ok=True)
    folder=ROOT/'data/interim/download_manifests/source_snapshots/webui-7k-elements'
    revision=read_json(folder/'info.json')['sha']
    terms_path=ROOT/'data/interim/download_manifests/webui-terms-acceptance.json'
    acceptance=read_json(terms_path) if terms_path.exists() else {}
    acceptance.update(explicit_cli_acceptance=True,terms_file='docs/WEBUI_COPYRIGHT.txt')
    write_json(terms_path,acceptance)
    tree=read_json(folder/'tree.json'); annotations=[]; review=[]; seen=set(); inspected=0
    import imagehash
    perceptual=[]; duplicate_count=0
    import hashlib
    for shard in [x for x in tree if x['path'].endswith('.parquet')]:
        path=download(f"https://huggingface.co/datasets/biglab/webui-7k-elements/resolve/{revision}/{shard['path']}",
                      ROOT/'data/raw/webui'/Path(shard['path']).name,
                      expected_sha256=shard.get('lfs',{}).get('oid'))
        table=pq.ParquetFile(path)
        for batch in table.iter_batches(batch_size=32):
            for row in batch.to_pylist():
                inspected+=1
                # One desktop rendering per source sequence reduces repeated device views.
                # Page/domain identity is absent: this is NOT a guaranteed unique-site sample.
                if row['key_name']!='default_1280-720': continue
                image_id=f'webui_{inspected:07d}'
                image,record,queue=convert_record(row,image_id,revision)
                if image.width < 1000: continue
                digest=hashlib.sha256(image.tobytes()).hexdigest()
                phash=imagehash.phash(image)
                if digest in seen or any(phash-other<=4 for other in perceptual):
                    duplicate_count+=1;continue
                seen.add(digest)
                perceptual.append(phash)
                record.update(source_row_index=inspected-1,source_file=path.name,image_sha256=digest)
                image_path=ROOT/f'data/processed/webui/images/{image_id}.png'
                if image_path.exists():
                    existing=Image.open(image_path).convert('RGB')
                    if hashlib.sha256(existing.tobytes()).hexdigest()!=digest:raise FileExistsError('Existing WebUI image differs')
                else:image.save(image_path)
                annotations.append(record)
                review.extend({'image_id':image_id,**q} for q in queue)
                if len(annotations)<=12:
                    draw=ImageDraw.Draw(image)
                    for a in record['annotations']: draw.rectangle(a['bbox_xyxy'],outline='red',width=2)
                    image.thumbnail((1200,900)); image.save(ROOT/f'data/processed/webui/preview/{image_id}.jpg')
                if len(annotations)>=args.limit: break
            if len(annotations)>=args.limit: break
        if len(annotations)>=args.limit: break
    from common import safe_generated
    safe_generated(ROOT/'data/processed/webui/annotations.jsonl',annotations)
    write_jsonl(ROOT/'data/processed/webui/mapping_review.jsonl',review)
    write_json(ROOT/'reports/statistics/webui.json',{'images':len(annotations),'rows_inspected':inspected,
        'boxes':sum(len(r['annotations']) for r in annotations),'review_items':len(review),
        'revision':revision,'duplicate_candidates_skipped':duplicate_count,
        'original_elements':sum(r['original_element_count'] for r in annotations),
        'ignored_non_actionable':sum(r['ignored_non_actionable'] for r in annotations),
        'duplicate_mapped_boxes_removed':sum(r['duplicate_mapped_boxes_removed'] for r in annotations),
        'review_reasons':dict(Counter(r['reason'] for r in review)),
        'dimensions':dict(Counter(f'{r["width"]}x{r["height"]}' for r in annotations)),
        'images_with_no_mapped_boxes':sum(not r['annotations'] for r in annotations),
        'selection':'default_1280-720 only; unique pixels and pHash distance >4',
        'classes':dict(Counter(CLASSES[a['class_id']] for r in annotations for a in r['annotations']))})

if __name__=='__main__':
    main()
