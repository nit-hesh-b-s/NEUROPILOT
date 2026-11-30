"""One predeclared training-only mixture experiment; no held-out diagnostic is read."""
from pathlib import Path
from common import ROOT,read_json,read_jsonl,write_json,sha256
from bilstm_training import fit
from train_rebuild_bilstm import verified_inputs,assess

def main():
    data=ROOT/'data/processed/rebuild_v4';verified_inputs(data)
    output=ROOT/'artifacts/model_rebuild/bilstm_recovery_v1'
    output.mkdir(parents=True,exist_ok=False)
    training=read_jsonl(data/'nlp/train.jsonl')
    # Weighting uses source/intent labels from TRAIN ONLY, never per-test errors.
    weights=[(4.0 if r['source']=='template_generated' else 1.0)*(2.0 if r['intent']=='OUT_OF_SCOPE' else 1.0) for r in training]
    config=read_json(ROOT/'artifacts/phase2/bilstm_s2/run.json')['config']
    config.update(seed=20261201,embedding_dim=128,hidden_size=128,dropout=.3,learning_rate=.0008,batch_size=48,epochs=30,patience=6,max_tokens=96,threads=2,device='cpu')
    metadata={'dataset_identity':sha256(data/'manifest.json'),'selection_split':'val','test_used_for_selection':False,
        'tier_banner':'TRAIN/VAL INCLUDE SILVER LABELS','sampling_policy':{'legacy_train_weight':4,'OOS_train_multiplier':2},
        'promotion_criteria':'At least original legacy validation macro-F1, span F1 and OOS recall; also review new validation; no automatic promotion'}
    fit(data/'nlp',output,config,metadata,sampling_weights=weights)
    validation=read_jsonl(data/'nlp/val.jsonl')
    legacy=[r for r in validation if r['source']=='template_generated']
    new=[r for r in validation if r['source']!='template_generated']
    report={'selection_split':'val','heldout_test_read':False,'promotion':False}
    for name,rows in [('legacy',legacy),('expanded',new)]:
        report[name]={'original':assess(ROOT/'artifacts/phase2/bilstm_s2/best.pt',rows),'recovery':assess(output/'best.pt',rows)}
    old=report['legacy']['original']['metrics'];candidate=report['legacy']['recovery']['metrics']
    report['legacy_gate_passed']=all(candidate[k]>=old[k] for k in ['intent_macro_f1','slot_entity_f1']) and candidate['intent_per_class']['OUT_OF_SCOPE']['recall']>=old['intent_per_class']['OUT_OF_SCOPE']['recall']
    write_json(output/'recovery_validation.json',report)
    print({'completed':True,'legacy_gate_passed':report['legacy_gate_passed'],'promoted':False})
if __name__=='__main__':main()
