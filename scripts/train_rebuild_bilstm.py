"""Train on frozen rebuild train/val only; final silver diagnostics require an explicit flag."""
import argparse, copy, json, time
from pathlib import Path
from collections import Counter
from common import ROOT,INTENTS,read_json,read_jsonl,write_json,write_jsonl,sha256,utcnow
from bilstm_training import fit,load_checkpoint,evaluate,initialize
from nlp_metrics import entities
import torch

def verified_inputs(data,splits=("train","val")):
    manifest=read_json(data/"manifest.json")
    if manifest.get("human_approved")!=0 or manifest.get("label_tier")!="silver":
        raise ValueError("This experimental runner expects explicitly silver generated data")
    for split in splits:
        for section in ["nlp","goals"]:
            name=f"{section}/{split}.jsonl"
            if sha256(data/name)!=manifest["file_hashes"][name]:raise ValueError("Changed frozen input: "+name)
    for name in ["vocabulary","intent_to_id","slot_to_id"]:
        key=f"nlp/{name}.json"
        if sha256(data/key)!=manifest["file_hashes"][key]:raise ValueError("Changed mapping")
    if read_json(data/"nlp/intent_to_id.json")!={n:i for i,n in enumerate(INTENTS)}:raise ValueError("Changed intent IDs")
    return manifest

def encoded(rows,checkpoint):
    im=checkpoint["intent_to_id"];sm=checkpoint["slot_to_id"];v=checkpoint["vocabulary"]
    return [{**r,"token_ids":[v.get(t.casefold(),1) for t in r["tokens"]],
             "intent_id":im[r["intent"]],"slot_ids":[sm[t] for t in r["bio_tags"]]} for r in rows]

def assess(checkpoint_path,rows):
    torch.set_num_threads(2);model,checkpoint=load_checkpoint(checkpoint_path,"cpu")
    config={**checkpoint["config"],"batch_size":64}
    input_rows=encoded(rows,checkpoint)
    metrics,pred=evaluate(model,input_rows,config,checkpoint["slot_to_id"],torch.device("cpu"))
    tp=gold_total=pred_total=0;errors=[]
    for row,p in zip(rows,pred):
        spans,bad=entities(p["bio_tags"])
        expected={(s["type"],s["start"],s["end"]) for s in row["slots"]}
        actual={(kind,row["token_offsets"][a][0],row["token_offsets"][b-1][1]) for kind,a,b in spans}
        tp+=len(expected&actual);gold_total+=len(expected);pred_total+=len(actual)
        if p["intent_id"]!=row["intent_id"] or expected!=actual:
            errors.append({"id":row["id"],"text":row["text"],"actual_intent":row["intent"],
                "predicted_intent":INTENTS[p["intent_id"]],"actual_char_spans":sorted(expected),"predicted_char_spans":sorted(actual),
                "invalid_bio_transitions":bad})
    metrics["slot_character_span_f1"]=2*tp/(gold_total+pred_total) if gold_total+pred_total else 0
    return {"metrics":metrics,"errors":errors[:50],"error_count":len(errors),"checkpoint_sha256":sha256(checkpoint_path),
            "cohorts":{source:len([r for r in rows if r["source"]==source]) for source in sorted({r["source"] for r in rows})}}

def train(data,output):
    manifest=verified_inputs(data)
    if output.exists():raise FileExistsError("Preserve existing training run")
    output.mkdir(parents=True)
    identity=sha256(data/"manifest.json")
    write_json(output/"input_manifest.json",manifest)
    base=read_json(ROOT/"artifacts/phase2/bilstm_s2/run.json")["config"]
    configs=[
      ("compact",{"embedding_dim":96,"hidden_size":96,"dropout":.15,"learning_rate":.0015,"batch_size":64}),
      ("wide",{"embedding_dim":192,"hidden_size":160,"dropout":.25,"learning_rate":.001,"batch_size":48}),
      ("regularized",{"embedding_dim":128,"hidden_size":128,"dropout":.4,"learning_rate":.0007,"batch_size":32})]
    metadata={"dataset_identity":identity,"dataset_root":str(data),"tier_policy":"explicit_silver_development",
        "tier_banner":"TRAIN/VAL INCLUDE SILVER LABELS","selection_split":"val","test_used_for_selection":False,
        "created_at":utcnow(),"training_inputs":["nlp/train.jsonl","nlp/val.jsonl"],"all_labels":"silver"}
    print("!"*60+"\nTRAIN/VAL INCLUDE SILVER LABELS\n"+"!"*60,flush=True)
    trials=[]
    for name,changes in configs:
        config={**base,**changes,"device":"cpu","threads":2,"epochs":16,"patience":4,"max_tokens":96,"seed":20261126}
        folder=output/("pilot_"+name);folder.mkdir()
        print("Starting pilot "+name,flush=True)
        result=fit(data/"nlp",folder,config,copy.deepcopy(metadata))
        trials.append({"name":name,"run":str(folder),"score":result["validation_selection_score"],"changes":changes})
        write_json(output/"pilot_results.json",trials)
    chosen=max(trials,key=lambda r:r["score"]);final=[]
    for seed in [20261126,20261127,20261128]:
        config={**base,**chosen["changes"],"device":"cpu","threads":2,"epochs":35,"patience":6,"max_tokens":96,"seed":seed}
        folder=output/("seed_"+str(seed));folder.mkdir()
        print("Starting final seed "+str(seed),flush=True)
        result=fit(data/"nlp",folder,config,copy.deepcopy(metadata))
        final.append({"seed":seed,"run":str(folder),"score":result["validation_selection_score"]})
        write_json(output/"seed_results.json",final)
    selected=max(final,key=lambda r:r["score"])
    validation=read_jsonl(data/"nlp/val.jsonl")
    comparison={"split":"val","labels":"silver","old":assess(ROOT/"artifacts/phase2/bilstm_s2/best.pt",validation),
                 "new":assess(Path(selected["run"])/"best.pt",validation)}
    write_json(output/"comparison_val.json",comparison)
    write_json(output/"selection.json",{"selected":selected,"pilot_choice":chosen,"test_used_for_selection":False,
        "data_manifest_sha256":identity,"selected_at":utcnow(),"status":"trained_validation_selected"})
    # Learning curves are real logged losses/validation metrics, not invented charts.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    history=read_json(Path(selected["run"])/"history.json")
    fig,axes=plt.subplots(1,2,figsize=(10,4))
    axes[0].plot([r["epoch"] for r in history],[r["train_loss"] for r in history]);axes[0].set_title("Training loss")
    axes[1].plot([r["epoch"] for r in history],[r["selection_score"] for r in history]);axes[1].set_title("Silver validation joint F1")
    fig.tight_layout();fig.savefig(output/"learning_curves.png");plt.close(fig)
    print(json.dumps({"completed":True,"selected":selected,"val_comparison":{k:comparison[k]["metrics"] for k in ["old","new"]}}),flush=True)

def diagnostic(data,output,allow):
    if not allow:raise ValueError("Use --silver-diagnostic to acknowledge this is NOT gold test evaluation")
    selected=read_json(output/"selection.json")
    marker=output/"comparison_silver_test.json"
    if marker.exists():raise FileExistsError("Final diagnostic is immutable; do not tune after viewing it")
    if sha256(data/"manifest.json")!=selected["data_manifest_sha256"]:raise ValueError("Changed dataset")
    verified_inputs(data,splits=("test",))
    rows=read_jsonl(data/"nlp/test.jsonl")
    report={"split":"new_family_heldout_silver_diagnostic","gold":False,"selection_frozen_before_test":True,
        "old":assess(ROOT/"artifacts/phase2/bilstm_s2/best.pt",rows),
        "new":assess(Path(selected["selected"]["run"])/"best.pt",rows)}
    write_json(marker,report)
    print(json.dumps({k:report[k]["metrics"] for k in ["old","new"]}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--data",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--evaluate",action="store_true");p.add_argument("--silver-diagnostic",action="store_true");a=p.parse_args()
    if a.evaluate:diagnostic(a.data.resolve(),a.output.resolve(),a.silver_diagnostic)
    else:train(a.data.resolve(),a.output.resolve())
