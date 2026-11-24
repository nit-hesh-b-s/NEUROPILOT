"""Generate an offline visual review page, and apply explicit reviewer decisions."""
import argparse
import copy
import json
from common import ROOT, read_jsonl, read_json, write_jsonl, utcnow, CLASSES
from download_webui import to_yolo

def apply_decisions(rows,decisions,require_fingerprint=False):
    from review_support import fingerprint
    by_id={r['id']:copy.deepcopy(r) for r in rows}
    seen=set()
    for d in decisions:
        if d['id'] in seen:raise ValueError('Duplicate record decisions')
        seen.add(d['id'])
        if d.get('dataset','vision')!='vision':raise ValueError('Use the corresponding dataset review importer')
        if not d.get('reviewer','').strip(): raise ValueError('Named reviewer required')
        if d['decision'] not in ['reviewed','rejected']: raise ValueError('Invalid review decision')
        row=by_id[d['id']]
        decision_hash=fingerprint(d)
        if any(h.get('decision_sha256')==decision_hash for h in row.get('review_history',[])):continue
        if require_fingerprint and not d.get('record_sha256'):raise ValueError('Missing source fingerprint; export a current review decision from the interface')
        if d.get('record_sha256') and d['record_sha256']!=fingerprint(row):raise ValueError('Stale decision: source record changed; reload and review again')
        source_hash=fingerprint(row)
        annotations=copy.deepcopy(d.get('annotations',row['annotations']))
        if not isinstance(annotations,list):raise ValueError('Annotations must be an array')
        for a in annotations:
            if d['decision']=='reviewed':
                if type(a['class_id']) is not int or a['class_id'] not in range(6): raise ValueError('Invalid class')
                to_yolo(a['bbox_xyxy'],row['width'],row['height'])
            a.update(review_status=d['decision'],annotation_source='human_corrected_or_accepted')
        row.setdefault('review_history',[]).append({'reviewer':d['reviewer'],'timestamp':utcnow(),
            'decision':d['decision'],'previous_annotations':row['annotations'],'decision_sha256':decision_hash,
            'source_record_sha256':source_hash,'decision_record':copy.deepcopy(d),
            'note':d.get('note',''),'client_reviewed_at':d.get('reviewed_at')})
        row.update(annotations=annotations,review_status=d['decision'],reviewer=d['reviewer'])
    return list(by_id.values())

def make_page(rows):
    from pathlib import Path
    import shutil
    from review_support import command_source, fingerprint,recorded_decision,recorded_approval
    from collections import Counter
    output=ROOT/'data/interim/annotation_review';output.mkdir(parents=True,exist_ok=True)
    audit_path=ROOT/'reports/validation/qa_audit.json'
    audit=read_json(audit_path) if audit_path.exists() else {}
    findings=audit.get('findings',{})
    def decorate(items,kind):
        result=[]
        for source in items:
            row=copy.deepcopy(source);row['record_sha256']=fingerprint(source)
            row['recorded_decision_valid']=recorded_decision(source);row['recorded_approval_valid']=recorded_approval(source)
            row['automated_findings']=findings.get(kind,{}).get(row['id'],[])
            result.append(row)
        return result
    vision=decorate(rows,'vision')
    commands=decorate(command_source(),'nlp')
    web_source=ROOT/'data/interim/annotation_review/webui_reviewed.jsonl'
    if not web_source.exists():web_source=ROOT/'data/processed/webui/annotations.jsonl'
    webui=decorate(read_jsonl(web_source),'webui')
    quarantine={}
    quarantine_file=ROOT/'data/interim/qa/webui/quarantine_audit.jsonl'
    if not quarantine_file.exists():quarantine_file=ROOT/'data/processed/webui/mapping_review.jsonl'
    for item in read_jsonl(quarantine_file):
        quarantine.setdefault(item['image_id'],Counter())[item.get('qa_reason',item['reason'])]+=1
    for row in webui:
        row.update(image_path=f"data/processed/webui/images/{row['id']}.png",page_family='WebUI supplementary',
                   split=row.get('source_split','train'),quarantine_summary=dict(quarantine.get(row['id'],{})))
    from common import INTENTS,SLOTS,write_json
    write_json(output/'review_data.json',{'workspace_key':str(ROOT),'classes':CLASSES,'intents':INTENTS,
        'slots':SLOTS,'vision':vision,'nlp':commands,'webui':webui})
    for filename in ['review_ui.html','review_ui.js','review_ui.css']:
        shutil.copy2(Path(__file__).with_name(filename),output/('index.html' if filename.endswith('.html') else filename))

def main():
    p=argparse.ArgumentParser();p.add_argument('--decisions');args=p.parse_args()
    reviewed=ROOT/'data/interim/annotation_review/reviewed.jsonl'
    from review_support import visual_source
    rows=visual_source()
    if args.decisions:
        rows=apply_decisions(rows,read_json(args.decisions),require_fingerprint=True);write_jsonl(reviewed,rows)
    make_page(rows);print('Generated review package. Start: python scripts/serve_review.py --port 8765');print('Review page: http://127.0.0.1:8765/data/interim/annotation_review/index.html')

if __name__=='__main__':main()
