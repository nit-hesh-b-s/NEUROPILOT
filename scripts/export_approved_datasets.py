"""Strict approval-only exports and default gold-test train/validation exports."""
import argparse
from collections import Counter
from datetime import datetime,timezone
import shutil
import yaml
from common import ROOT,INTENTS,SLOTS,CLASSES,read_json,write_json,write_jsonl,sha256,utcnow
from review_support import command_source,visual_source,fingerprint,recorded_approval,recorded_decision
from prepare_nlp import bio
from download_webui import to_yolo
from training_gate import source_integrity,verify_artifacts

FORMAT_VERSION=2

def export_approved(commands,images,target):
    target=target.resolve()
    if ROOT.resolve() not in target.parents:raise ValueError('Approved export must remain within workspace')
    integrity=source_integrity(commands,images,ROOT)
    signature=fingerprint({'format_version':FORMAT_VERSION,'commands':commands,'images':images})
    marker=target/'approval_manifest.json'
    reuse=False
    if marker.exists():
        previous=read_json(marker)
        if previous.get('format_version')==FORMAT_VERSION and previous.get('signature')==signature:
            problems=verify_artifacts(target,previous)
            if problems or any(integrity.values()):
                result={**previous,'artifact_validation_errors':problems,'source_integrity_errors':integrity}
                for kind in ['nlp','vision']:
                    result[kind]={**previous[kind],'decision':'NOT READY','blockers':previous[kind].get('blockers',[])+problems+[str(e) for e in integrity[kind]]}
                return result
            reuse=True
    if target.exists() and any(target.iterdir()) and not reuse:
        archive=ROOT/'data/interim/approved_exports'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        if ROOT.resolve() not in archive.resolve().parents:raise ValueError('Archive path escapes workspace')
        archive.parent.mkdir(parents=True,exist_ok=True);target.rename(archive)
    target.mkdir(parents=True,exist_ok=True)
    accepted_commands=[r for r in commands if recorded_approval(r)]
    accepted_images=[r for r in images if recorded_approval(r)]
    approved_commands=accepted_commands if not integrity['nlp'] else []
    approved_images=accepted_images if not integrity['vision'] else []
    prepared=[{**r,**bio(r),'label_tier':'gold'} for r in approved_commands]
    vocabulary={'<PAD>':0,'<UNK>':1}
    for token in sorted({t.casefold() for r in prepared if r['split']=='train' for t in r['tokens']}):vocabulary[token]=len(vocabulary)
    intent_map={s:i for i,s in enumerate(INTENTS)}
    slot_map={s:i for i,s in enumerate(['O']+[f'{p}-{s}' for s in SLOTS for p in ['B','I']])}
    nlp_counts={s:0 for s in ['train','val','test']};vision_counts={s:0 for s in nlp_counts}
    classes=Counter();classes_by_split={s:Counter() for s in nlp_counts};intent_distribution={s:Counter() for s in nlp_counts}
    for split in nlp_counts:
        subset=[{**r,'token_ids':[vocabulary.get(t.casefold(),1) for t in r['tokens']],
            'intent_id':intent_map[r['intent']],'slot_ids':[slot_map[t] for t in r['bio_tags']]} for r in prepared if r['split']==split]
        nlp_counts[split]=len(subset);intent_distribution[split].update(r['intent'] for r in subset)
        if subset:write_jsonl(target/f'nlp/{split}.jsonl',subset)
    if prepared:
        write_json(target/'nlp/vocabulary.json',vocabulary);write_json(target/'nlp/intent_to_id.json',intent_map);write_json(target/'nlp/slot_to_id.json',slot_map)
        write_json(target/'nlp/id_to_intent.json',{i:name for name,i in intent_map.items()});write_json(target/'nlp/id_to_slot.json',{i:name for name,i in slot_map.items()})
    if approved_images:
        for split in vision_counts:
            for kind in ['images','labels']:(target/f'vision/{kind}/{split}').mkdir(parents=True,exist_ok=True)
    for row in approved_images:
        lines=[]
        for a in row['annotations']:
            if a.get('review_status')=='rejected':continue
            box=to_yolo(a['bbox_xyxy'],row['width'],row['height'])
            lines.append(str(a['class_id'])+' '+' '.join(f'{v:.8f}' for v in box))
            name=CLASSES[a['class_id']];classes[name]+=1;classes_by_split[row['split']][name]+=1
        shutil.copy2(ROOT/row['image_path'],target/f'vision/images/{row["split"]}/{row["id"]}.png')
        (target/f'vision/labels/{row["split"]}/{row["id"]}.txt').write_text('\n'.join(lines)+('\n' if lines else ''),encoding='utf-8')
        vision_counts[row['split']]+=1
    if approved_images:
        write_jsonl(target/'vision/provenance.jsonl',[{**r,'label_tier':'gold'} for r in approved_images])
        (target/'vision/data.yaml').write_text(yaml.safe_dump({'path':(target/'vision').as_posix(),'train':'images/train','val':'images/val','test':'images/test','names':dict(enumerate(CLASSES))},sort_keys=False),encoding='utf-8')
    pending_commands=sum(not recorded_decision(r) for r in commands);pending_images=sum(not recorded_decision(r) for r in images)
    blockers={'nlp':[f'{pending_commands} commands lack a verifiable recorded reviewer decision'] if pending_commands else [],
              'vision':[f'{pending_images} images lack a verifiable recorded reviewer decision'] if pending_images else []}
    for kind,counts in [('nlp',nlp_counts),('vision',vision_counts)]:
        for split,count in counts.items():
            if not count:blockers[kind].append(f'No approved {split} records')
        blockers[kind].extend(f'Source integrity: {e}' for e in integrity[kind])
    missing_intents=[name for name in INTENTS if not intent_distribution['train'][name]]
    if missing_intents:blockers['nlp'].append('Missing approved training intents: '+', '.join(missing_intents))
    for split in vision_counts:
        missing=[name for name in CLASSES if not classes_by_split[split][name]]
        if missing:blockers['vision'].append(f'Missing approved {split} classes: '+', '.join(missing))
    exported={p.relative_to(target).as_posix():sha256(p) for p in target.rglob('*') if p.is_file() and p.name!='approval_manifest.json'}
    result={'format_version':FORMAT_VERSION,'dataset_version':'phase1-'+signature[:16],'exported_at':utcnow(),'signature':signature,
        'export_status':'NO_APPROVED_RECORDS' if not(prepared or approved_images) else 'APPROVED_PARTIAL',
        'annotation_status':'Only explicit source-fingerprinted reviewer decisions; schema/fixture verification never grants approval.',
        'nlp':{'human_accepted_recorded':len(accepted_commands),'human_approved':len(prepared),'splits':nlp_counts,'pending_review':pending_commands,
            'rejected':sum(r['review_status']=='rejected' and recorded_decision(r) for r in commands),'intent_distribution':{s:dict(c) for s,c in intent_distribution.items()},
            'slot_distribution':dict(Counter(a['type'] for r in prepared for a in r['slots'])),'blockers':blockers['nlp'],'decision':'NOT READY' if blockers['nlp'] else 'READY'},
        'vision':{'human_accepted_recorded':len(accepted_images),'human_approved_images':len(approved_images),'human_approved_boxes':sum(classes.values()),
            'splits':vision_counts,'classes':dict(classes),'classes_by_split':{s:dict(c) for s,c in classes_by_split.items()},'pending_review':pending_images,
            'rejected':sum(r['review_status']=='rejected' and recorded_decision(r) for r in images),'blockers':blockers['vision'],'decision':'NOT READY' if blockers['vision'] else 'READY'},
        'source_provenance':{'command_source_sha256':fingerprint(commands),'image_source_sha256':fingerprint(images),
            'seed':20261112,'nlp_records':[{'id':r['id'],'split':r['split'],'group_id':r['group_id'],'approval_event':r['review_history'][-1]['decision_sha256']} for r in approved_commands],
            'vision_records':[{'id':r['id'],'split':r['split'],'group_id':r['group_id'],'image_sha256':sha256(ROOT/r['image_path']),'approval_event':r['review_history'][-1]['decision_sha256']} for r in approved_images]},
        'exported_file_hashes':exported,'source_integrity_errors':integrity,'artifact_validation_errors':[],
        'policy':'No provisional fixture or WebUI mapping enters approved exports. Missing approvals create a manifest only, not empty training corpora. No training executed.'}
    result['artifact_validation_errors']=verify_artifacts(target,result)
    if result['artifact_validation_errors']:
        for kind in ['nlp','vision']:result[kind]['decision']='NOT READY';result[kind]['blockers'].extend(result['artifact_validation_errors'])
    if all(result[kind]['decision']=='READY' for kind in ['nlp','vision']):result['export_status']='READY'
    result['schemas']={'intents':INTENTS,'slots':SLOTS,'visual_classes':dict(enumerate(CLASSES))}
    result['remaining_blockers']={kind:result[kind]['blockers'] for kind in ['nlp','vision']}
    result['readiness']={kind:result[kind]['decision'] for kind in ['nlp','vision']}
    write_json(marker,result)
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--require-ready',action='store_true');p.add_argument('--dataset',choices=['all','nlp','vision'],default='all')
    p.add_argument('--tier-policy',choices=['gold-test','strict'],default='gold-test')
    args=p.parse_args()
    if args.tier_policy=='gold-test':
        from tiered_data import prepare_tiered,enforce_tiers,BANNER
        from common import read_jsonl
        result=prepare_tiered(command_source(),visual_source(),
            natural=read_jsonl(ROOT/'data/interim/annotation_review/natural_test.jsonl'))
        print(BANNER)
        for kind in ['nlp','vision'] if args.dataset=='all' else [args.dataset]:
            enforce_tiers(result['tier_counts'][kind])
            print(kind,result['tier_counts'][kind])
        print('Exported train/val only. Test evaluation requires 100% gold.')
        return
    result=export_approved(command_source(),visual_source(),ROOT/'data/processed/training_ready')
    write_json(ROOT/'reports/statistics/approved_datasets.json',result)
    print(f'Approved commands: {result["nlp"]["human_approved"]}; approved images: {result["vision"]["human_approved_images"]}; approved boxes: {result["vision"]["human_approved_boxes"]}')
    requested=['nlp','vision'] if args.dataset=='all' else [args.dataset]
    if args.require_ready and any(result[k]['decision']!='READY' for k in requested):
        for kind in requested:
            for problem in result[kind]['blockers']:print(f'{kind}: {problem}')
        raise SystemExit('NOT READY: real reviewer decisions and valid independent approved splits are required.')

if __name__=='__main__':main()
