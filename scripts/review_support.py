"""Shared review fingerprints and frozen split checks. No annotation approval is inferred."""
import hashlib
import json
import copy
from common import ROOT,read_jsonl

def recorded_decision(row):
    history=row.get('review_history',[])
    if not history:return False
    event=history[-1];decision=event.get('decision_record')
    if not isinstance(decision,dict):return False
    valid=(row.get('review_status') in ['reviewed','rejected'] and event.get('decision')==row['review_status']
        and bool(event.get('reviewer','').strip()) and event.get('reviewer')==decision.get('reviewer')
        and event.get('decision_sha256')==fingerprint(decision)
        and isinstance(event.get('source_record_sha256'),str) and len(event['source_record_sha256'])==64
        and decision.get('record_sha256')==event['source_record_sha256'] and decision.get('id')==row.get('id'))
    if not valid:return False
    if 'text' in row:
        previous=event.get('previous',{})
        return all(row.get(key)==decision.get(key,previous.get(key)) for key in ['text','intent','slots'])
    expected=copy.deepcopy(decision.get('annotations',event.get('previous_annotations',[])))
    for annotation in expected:
        annotation.update(review_status=decision['decision'],annotation_source='human_corrected_or_accepted')
        if row.get('source_dataset')=='WebUI' and decision['decision']=='reviewed':
            from download_webui import to_yolo
            try:annotation['yolo']=to_yolo(annotation['bbox_xyxy'],row['width'],row['height'])
            except (KeyError,ValueError):return False
    return row.get('annotations')==expected

def recorded_approval(row):
    return row.get('review_status')=='reviewed' and recorded_decision(row)

def fingerprint(row):
    return hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def command_source():
    reviewed=ROOT/'data/interim/annotation_review/commands_reviewed.jsonl'
    return read_jsonl(reviewed if reviewed.exists() else ROOT/'data/processed/nlp/annotated_source.jsonl')

def visual_source(root=None):
    root=root or ROOT
    reviewed=root/'data/interim/annotation_review/reviewed.jsonl'
    rows=read_jsonl(reviewed if reviewed.exists() else root/'data/interim/annotation_review/proposals.jsonl')
    existing={r['id'] for r in rows}
    rows.extend(r for r in read_jsonl(root/'data/raw/custom_screenshots/qa_holdout_metadata.jsonl') if r['id'] not in existing)
    existing={r['id'] for r in rows}
    rows.extend(r for r in read_jsonl(root/'data/raw/custom_screenshots/phase1_validation_metadata.jsonl') if r['id'] not in existing)
    return rows

def preserve_splits(rows,frozen):
    result=[]
    for row in rows:
        if row['id'] not in frozen:raise ValueError(f'No frozen assignment for {row["id"]}')
        original=frozen[row['id']]
        result.append({**row,'authored_group_id':row.get('authored_group_id',row['group_id']),
                       'split':original['split'],'group_id':original['group_id']})
    groups={}
    for row in result:
        previous=groups.setdefault(row['group_id'],row['split'])
        if previous!=row['split']:raise ValueError('Frozen group spans multiple splits')
    return result
