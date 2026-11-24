"""Record explicit WebUI reviews separately; never merge supplementary data into gold."""
import argparse
import copy
from common import ROOT,read_json,read_jsonl,write_jsonl,utcnow
from review_support import fingerprint,visual_source
from download_webui import to_yolo

def apply_webui_decisions(rows,decisions):
    rows=copy.deepcopy(rows);by_id={r['id']:r for r in rows};seen=set()
    for decision in decisions:
        if decision.get('dataset')!='webui':raise ValueError('Expected WebUI decisions')
        if decision['id'] in seen:raise ValueError('Duplicate record decisions')
        seen.add(decision['id']);row=by_id[decision['id']]
        if not decision.get('reviewer','').strip():raise ValueError('Named reviewer required')
        if decision['decision'] not in ['reviewed','rejected']:raise ValueError('Invalid review decision')
        digest=fingerprint(decision)
        if any(h.get('decision_sha256')==digest for h in row.get('review_history',[])):continue
        if decision.get('record_sha256')!=fingerprint(row):raise ValueError('Stale WebUI decision')
        source_hash=fingerprint(row)
        annotations=copy.deepcopy(decision['annotations'])
        for a in annotations:
            if decision['decision']=='reviewed':
                if type(a['class_id']) is not int or a['class_id'] not in range(6):raise ValueError('Invalid class')
                a['yolo']=to_yolo(a['bbox_xyxy'],row['width'],row['height'])
            a.update(review_status=decision['decision'],annotation_source='human_corrected_or_accepted')
        row.setdefault('review_history',[]).append({'reviewer':decision['reviewer'],'timestamp':utcnow(),
            'previous_annotations':row['annotations'],'decision':decision['decision'],'decision_sha256':digest,'note':decision.get('note',''),
            'source_record_sha256':source_hash,'decision_record':copy.deepcopy(decision)})
        row.update(annotations=annotations,review_status=decision['decision'])
    return rows

def main():
    p=argparse.ArgumentParser();p.add_argument('--decisions',required=True);args=p.parse_args()
    target=ROOT/'data/interim/annotation_review/webui_reviewed.jsonl'
    rows=read_jsonl(target if target.exists() else ROOT/'data/processed/webui/annotations.jsonl')
    write_jsonl(target,apply_webui_decisions(rows,read_json(args.decisions)))
    from review_annotations import make_page
    make_page(visual_source())

if __name__=='__main__':main()
