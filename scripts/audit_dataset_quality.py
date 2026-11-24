"""Offline, exhaustive rule-based QA. Findings are proposals, never human approvals."""
from collections import Counter,defaultdict
import difflib
import math
import re
from PIL import Image,ImageDraw
from common import ROOT,CLASSES,read_json,read_jsonl,write_json,write_jsonl,canonical,sha256,utcnow
from review_support import command_source,visual_source,recorded_approval
from prepare_nlp import bio,template_skeleton
from download_webui import to_yolo,map_labels

def iou(a,b):
    intersection=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    union=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-intersection
    return intersection/union if union>0 else 0

def preview(row,path,destination):
    image=Image.open(path).convert('RGB');image.thumbnail((1280,850));scale=image.width/row['width']
    sheet=Image.new('RGB',(max(1000,image.width),image.height+62),'#f0f4f9');sheet.paste(image,(0,62));draw=ImageDraw.Draw(sheet)
    colors=['#d13232','#137ac4','#b66f00','#9a3ac0','#168b57','#d83286']
    draw.text((8,5),row['id']+' | '+row.get('split',row.get('source_split','supplementary'))+' | AUTOMATIC PROPOSALS',fill='black')
    x=8
    for cls,name in enumerate(CLASSES):draw.text((x,30),f'{cls} {name}',fill=colors[cls]);x+=160
    for index,a in enumerate(row['annotations']):
        b=a['bbox_xyxy'];box=[b[0]*scale,b[1]*scale+62,b[2]*scale,b[3]*scale+62]
        draw.rectangle(box,outline=colors[a['class_id']],width=2)
        draw.text((box[0]+1,max(62,box[1]-12)),f'{index}:{a["class_id"]}',fill=colors[a['class_id']],stroke_width=1,stroke_fill='white')
    destination.parent.mkdir(parents=True,exist_ok=True);sheet.save(destination,quality=88)

def audit_commands(rows):
    findings={};structural=[];issues=Counter();groups=defaultdict(list);seen={};duplicates=[]
    allowed={'OPEN_WEBSITE':{'WEBSITE','URL','TARGET'},'SEARCH':{'QUERY','WEBSITE','URL'},
        'FIND_DOCUMENT':{'QUERY','FILE_NAME','WEBSITE','URL'},'DOWNLOAD_FILE':{'TARGET','FILE_NAME','URL','DESTINATION'},
        'NAVIGATE_BACK':set(),'SCROLL':{'DIRECTION','AMOUNT'},'OUT_OF_SCOPE':set()}
    required={'OPEN_WEBSITE':{'WEBSITE','URL','TARGET'},'SEARCH':{'QUERY'},'FIND_DOCUMENT':{'QUERY','FILE_NAME'},
              'DOWNLOAD_FILE':{'TARGET','FILE_NAME','URL'},'SCROLL':{'DIRECTION'}}
    for row in rows:
        flags=[]
        try:bio(row)
        except Exception as exc:structural.append({'id':row['id'],'error':str(exc)});flags.append('STRUCTURAL_ERROR: '+str(exc))
        labels={s['type'] for s in row['slots']};intent=row['intent']
        if labels-allowed[intent]:flags.append('SLOT_INTENT_MISMATCH: '+str(sorted(labels-allowed[intent])))
        if intent in required and not labels&required[intent]:flags.append('MISSING_EXPECTED_ARGUMENT')
        for slot in row['slots']:
            value=slot['text'].casefold()
            if slot['type']=='WEBSITE' and ('://' in value or '/' in value):flags.append('WEBSITE_URL_DISTINCTION')
            if slot['type']=='DIRECTION' and value not in ['up','down','left','right','top','bottom']:flags.append('UNKNOWN_SCROLL_DIRECTION')
            if slot['type']=='TARGET' and intent=='DOWNLOAD_FILE' and any(x in value for x in ['search result','readme link','overview','second result']):flags.append('AMBIGUOUS_DOWNLOAD_REFERENT: result/link is not necessarily a file')
            if slot['type']=='TARGET' and intent=='OPEN_WEBSITE' and any(x in value for x in ['current pdf','current document','selected report','selected research paper']):flags.append('CONTEXT_DEPENDENT_NAVIGATION: confirm OPEN_WEBSITE interpretation')
        if re.search(r'\b(plase|serch|scrol|netwrok)\b',row['text'],re.I):flags.append('INTENTIONAL_SPELLING_VARIANT: retain or correct explicitly')
        if intent=='OUT_OF_SCOPE' and any(x in row['text'].casefold() for x in ['do something','fix it','do the thing','somehow','take care of']):flags.append('AMBIGUOUS_UNSUPPORTED_COMMAND: verify rejection label')
        if flags:findings[row['id']]=flags;issues.update(f.split(':',1)[0] for f in flags)
        groups[row['group_id']].append(row)
        key=canonical(row['text'])
        if key in seen:duplicates.append([seen[key],row['id']])
        seen[key]=row['id']
    leakage={k:sorted({r['split'] for r in v}) for k,v in groups.items() if len({r['split'] for r in v})>1}
    cross=[];skeletons=defaultdict(dict)
    for row in rows:skeletons[row['intent']].setdefault(template_skeleton(row),row)
    for intent,items in skeletons.items():
        pairs=list(items.items())
        for i,(text,row) in enumerate(pairs):
            for other_text,other in pairs[i+1:]:
                if row['split']==other['split'] or row['group_id']==other['group_id']:continue
                similarity=difflib.SequenceMatcher(None,text,other_text).ratio()
                if similarity>=.92:cross.append({'left':row['id'],'right':other['id'],'similarity':round(similarity,4)})
    return findings,{'audited':len(rows),'human_approved':sum(recorded_approval(r) for r in rows),
        'structural_errors':structural,'flagged_records':len(findings),'finding_types':dict(issues),
        'split_counts':dict(Counter(r['split'] for r in rows)),'heldout_records':sum(r['split'] in ['val','test'] for r in rows),
        'duplicates':duplicates,'group_leakage':leakage,'near_identical_cross_split_candidates':cross,
        'template_groups':len(groups),'largest_groups':sorted([{'group_id':g,'records':len(v),'split':v[0]['split'],
            'intent':v[0]['intent'],'example':v[0]['text']} for g,v in groups.items()],key=lambda x:-x['records'])[:30]}

def audit_vision(rows):
    findings={};issues=Counter();invalid=[];overlaps=[];classes=Counter();split_classes=defaultdict(Counter);missing=[]
    for row in rows:
        flags=[];path=ROOT/row['image_path']
        try:
            with Image.open(path) as image:
                image.verify()
                if image.size!=(row['width'],row['height']):raise ValueError('Image dimensions mismatch')
        except Exception as exc:missing.append({'id':row['id'],'error':str(exc)});flags.append('IMAGE_ERROR')
        for index,a in enumerate(row['annotations']):
            classes[CLASSES[a['class_id']]]+=1;split_classes[row['split']][CLASSES[a['class_id']]]+=1
            try:to_yolo(a['bbox_xyxy'],row['width'],row['height'])
            except ValueError as exc:invalid.append({'id':row['id'],'box':index,'error':str(exc)});flags.append(f'INVALID_BOX: {index}')
            if a.get('expected_class') and a['expected_class']!=CLASSES[a['class_id']]:flags.append(f'FIXTURE_CLASS_CONFLICT: box {index}')
            name=a.get('accessible_name','').strip();href=a.get('href') or ''
            if not name:flags.append(f'MISSING_ACCESSIBLE_NAME: box {index}; verify icon/control visually')
            if a['class_id']==2 and re.search(r'\.(pdf|zip|docx?|xlsx?|csv|txt)(?:[?#].*)?$',href,re.I):flags.append(f'FILE_LINK_SEMANTICS: box {index}; review LINK vs DOWNLOAD_CONTROL')
            if a['class_id'] in [1,2] and re.search(r'\bdownload\b',name,re.I):flags.append(f'DOWNLOAD_TEXT_REVIEW: box {index}; do not infer file intent from text alone')
        for i,a in enumerate(row['annotations']):
            for j,b in enumerate(row['annotations'][i+1:],i+1):
                overlap=iou(a['bbox_xyxy'],b['bbox_xyxy'])
                if overlap>=.65:
                    overlaps.append({'id':row['id'],'boxes':[i,j],'iou':round(overlap,4),'classes':[a['class_id'],b['class_id']]})
                    flags.append(f'OVERLAP_REVIEW: boxes {i}/{j}, IoU {overlap:.2f}')
        if flags:findings[row['id']]=flags;issues.update(f.split(':',1)[0] for f in flags)
        preview(row,path,ROOT/f'data/interim/annotation_review/qa_previews/{row["id"]}.jpg')
    return findings,{'audited_images':len(rows),'audited_boxes':sum(classes.values()),'human_approved_images':sum(recorded_approval(r) for r in rows),
        'human_approved_boxes':sum(len(r['annotations']) for r in rows if recorded_approval(r)),
        'finding_types':dict(issues),'flagged_images':len(findings),'invalid_geometry':invalid,'missing_images':missing,
        'overlap_candidates':overlaps,'classes':dict(classes),'classes_by_split':{k:dict(v) for k,v in split_classes.items()},
        'missing_classes_by_split':{s:[c for c in CLASSES if not split_classes[s][c]] for s in ['train','val','test']},
        'missing_control_limit':'Geometry/DOM provenance audit cannot establish visual completeness; human inspection is required, especially external pages.',
        'heldout_test_limit':'Original NumPy views cover only three source pages. Added original held-out fixture challenges provide class coverage, but do not establish broad real-world generalization.'}

def quarantine_reason(item,width=1280,height=720):
    box=item.get('original_box',[])
    if len(box)!=4 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in box):return 'malformed_or_nonfinite'
    x1,y1,x2,y2=box
    if x2<=x1 or y2<=y1:return 'nonpositive_area'
    if x2<=0 or y2<=0 or x1>=width or y1>=height:return 'fully_offscreen'
    if min(x1,y1)<0 or x2>width or y2>height:return 'partially_clipped'
    return 'ambiguous_role_mapping'

def audit_webui(rows,queue):
    findings={};reliable=[];uncertain=[];classes=Counter();invalid=[]
    for row in rows:
        flags=[]
        for index,a in enumerate(row['annotations']):
            reasons=[];classes[CLASSES[a['class_id']]]+=1
            try:to_yolo(a['bbox_xyxy'],row['width'],row['height'])
            except ValueError as exc:reasons.append(str(exc));invalid.append({'id':row['id'],'box':index,'error':str(exc)})
            if map_labels(a['original_labels'])!=a['class_id']:reasons.append('Source role/class mismatch')
            if [v*a.get('coordinate_scale',1) for v in a['original_box']]!=a['bbox_xyxy']:reasons.append('Source scale/geometry mismatch')
            if a['bbox_xyxy'][2]-a['bbox_xyxy'][0]<8 or a['bbox_xyxy'][3]-a['bbox_xyxy'][1]<8:reasons.append('Very small control; inspect alignment')
            for j,b in enumerate(row['annotations']):
                if j!=index and iou(a['bbox_xyxy'],b['bbox_xyxy'])>=.8:reasons.append(f'Heavy overlap with box {j}');break
            proposal={'image_id':row['id'],'source_index':a['source_index'],'annotation':a,'human_approved':False,
                'audit_status':'uncertain' if reasons else 'schema_consistent_candidate','reasons':reasons,
                'limitation':'Source-role agreement and valid geometry do not prove screenshot alignment or correct action semantics.'}
            (uncertain if reasons else reliable).append(proposal)
            if reasons:flags.extend(f'BOX_{index}: {reason}' for reason in reasons)
        if flags:findings[row['id']]=flags
        preview(row,ROOT/f'data/processed/webui/images/{row["id"]}.png',ROOT/f'data/interim/annotation_review/webui_qa_previews/{row["id"]}.jpg')
    queue_categories=Counter(quarantine_reason(item) for item in queue)
    target=ROOT/'data/interim/qa/webui'
    write_jsonl(target/'schema_consistent_candidates.jsonl',reliable);write_jsonl(target/'uncertain_candidates.jsonl',uncertain)
    write_jsonl(target/'quarantine_audit.jsonl',({**r,'qa_reason':quarantine_reason(r),'human_approved':False} for r in queue))
    return findings,{'audited_images':len(rows),'audited_mappings':sum(classes.values()),'human_approved_images':sum(recorded_approval(r) for r in rows),
        'schema_consistent_candidates':len(reliable),'uncertain_candidates':len(uncertain),'invalid_geometry':invalid,
        'quarantined_elements':len(queue),'quarantine_categories':dict(queue_categories),'classes':dict(classes),
        'gold_merge_performed':False,'limitation':'All mapped boxes remain provisional, including schema-consistent candidates.'}

def main():
    commands=command_source();vision=visual_source();webui=read_jsonl(ROOT/'data/processed/webui/annotations.jsonl')
    queue=read_jsonl(ROOT/'data/processed/webui/mapping_review.jsonl')
    nlp_findings,nlp=audit_commands(commands);print(f'Audited {len(commands)} commands.',flush=True)
    vision_findings,visual=audit_vision(vision);print(f'Audited {len(vision)} screenshots.',flush=True)
    web_findings,web=audit_webui(webui,queue);print(f'Audited {len(webui)} WebUI records.',flush=True)
    web_reviews=ROOT/'data/interim/annotation_review/webui_reviewed.jsonl'
    if web_reviews.exists():
        actual_reviews=read_jsonl(web_reviews)
        web['human_approved_images']=sum(recorded_approval(r) for r in actual_reviews)
        web['human_approved_boxes']=sum(len(r['annotations']) for r in actual_reviews if recorded_approval(r))
    baseline=read_json(ROOT/'data/interim/qa_baseline/baseline.json');changed=[]
    for path,digest in baseline['files'].items():
        if not (ROOT/path).exists() or sha256(ROOT/path)!=digest:changed.append(path)
    result={'generated_at':utcnow(),'audit_type':'automated_rules_not_human_review','nlp':nlp,'vision':visual,'webui':web,
        'baseline_changed_files':changed,'findings':{'nlp':nlp_findings,'vision':vision_findings,'webui':web_findings}}
    write_json(ROOT/'reports/validation/qa_audit.json',result)
    write_jsonl(ROOT/'data/interim/annotation_review/nlp_review_queue.jsonl',sorted(
        ({'id':r['id'],'split':r['split'],'group_id':r['group_id'],'text':r['text'],'intent':r['intent'],
          'automated_findings':nlp_findings.get(r['id'],[]),'review_status':r['review_status']} for r in commands),
        key=lambda r:({'test':0,'val':1,'train':2}[r['split']],not bool(r['automated_findings']),r['id'])))
    print('QA report saved. Baseline changes:',changed)

if __name__=='__main__':main()
