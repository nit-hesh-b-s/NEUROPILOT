"""Apply explicit named human reviews without mutating the generated raw dataset."""
import argparse
import copy
from common import ROOT, read_json, read_jsonl, write_jsonl, utcnow
from prepare_nlp import bio
from review_support import command_source,fingerprint

def apply_command_decisions(rows,decisions,require_fingerprint=False):
    rows=copy.deepcopy(rows);by_id={r['id']:r for r in rows};seen=set()
    for decision in decisions:
        if decision['id'] in seen:raise ValueError('Duplicate record decisions')
        seen.add(decision['id'])
        if decision.get('dataset','nlp')!='nlp':raise ValueError('Expected NLP review decisions')
        if not decision.get('reviewer','').strip():raise ValueError('Actual reviewer name required')
        row=by_id[decision['id']];digest=fingerprint(decision)
        if any(h.get('decision_sha256')==digest for h in row.get('review_history',[])):continue
        if require_fingerprint and not decision.get('record_sha256'):raise ValueError('Missing source fingerprint; export a current command review')
        if decision.get('record_sha256') and decision['record_sha256']!=fingerprint(row):raise ValueError('Stale NLP decision')
        source_hash=fingerprint(row)
        if decision['decision'] not in ['reviewed','rejected']:raise ValueError('Invalid review decision')
        original=copy.deepcopy({k:row[k] for k in ['text','intent','slots','review_status']})
        for key in ['text','intent','slots']:
            if key in decision:row[key]=copy.deepcopy(decision[key])
        row['review_status']=decision['decision']
        if decision['decision']=='reviewed':bio(row)
        row.setdefault('review_history',[]).append({'reviewer':decision['reviewer'],'timestamp':utcnow(),
            'previous':original,'decision':decision['decision'],'decision_sha256':digest,'note':decision.get('note',''),
            'source_record_sha256':source_hash,'decision_record':copy.deepcopy(decision)})
    return rows

def main():
    p=argparse.ArgumentParser();p.add_argument('--decisions',required=True);args=p.parse_args()
    target=ROOT/'data/interim/annotation_review/commands_reviewed.jsonl'
    rows=apply_command_decisions(command_source(),read_json(args.decisions),require_fingerprint=True);write_jsonl(target,rows)
    from review_annotations import make_page
    from review_support import visual_source
    make_page(visual_source())

if __name__=='__main__':main()
