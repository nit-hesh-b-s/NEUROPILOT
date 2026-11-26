"""Normalize verified silver goal labels; export balanced train data and train/val-only cloud bundle."""
import argparse,copy,json,random,zipfile
from collections import Counter
from pathlib import Path
from common import ROOT,read_json,read_jsonl,write_json,write_jsonl,sha256
from rebuild_dataset import validate_goals,action

def normalized(row):
    row=copy.deepcopy(row);g=row["structured_goal"];corrections=[]
    # Explicitly requested ONE file is different from the number of search results.
    if "prepare one " in row["text"].lower() or "offer a " in row["text"].lower():
        if g["download_requirements"]["requested"]:g["download_requirements"]["max_files"]=1;corrections.append("explicit_single_file_count")
    if g["task_type"]=="atomic":
        mapping={"URL":"url","WEBSITE":"website","QUERY":"topic","TARGET":"target","FILE_NAME":"filename","DESTINATION":"destination","DIRECTION":"direction","AMOUNT":"amount_text"}
        for step in g["ordered_actions"]:step["arguments"]={mapping.get(k,k):v for k,v in step["arguments"].items()}
        if g["download_requirements"]["requested"]:
            target=g["ordered_actions"][0]["arguments"]
            g["ordered_actions"]=[action("identify_files",**target),action("request_approval","available"),action("download","approved"),action("verify_file","downloaded"),action("report")]
            g["download_requirements"]["max_files"]=1
            corrections.append("expanded_atomic_download_to_confirmed_workflow")
    row["automatic_label_normalizations"]=corrections
    return row

def export(data,output):
    if output.exists():raise FileExistsError("Choose a new Qwen export")
    source=read_json(data/"manifest.json")
    counts={};normalizations=Counter()
    for split in ["train","val","test"]:
        path=data/"goals"/(split+".jsonl")
        if sha256(path)!=source["file_hashes"]["goals/"+split+".jsonl"]:raise ValueError("Changed source")
        rows=[normalized(r) for r in read_jsonl(path)]
        validate_goals(rows)
        if split=="train":
            compound=[r for r in rows if r["id"].startswith("r1_g_")]
            atomic=[r for r in rows if not r["id"].startswith("r1_g_")]
            random.Random(20261126).shuffle(atomic)
            # Retain every compound training example; cap atomic dominance without touching held-out splits.
            rows=compound+atomic[:2*len(compound)]
        for row in rows:normalizations.update(row["automatic_label_normalizations"])
        write_jsonl(output/(split+".jsonl"),rows)
        counts[split]={"records":len(rows),"task_types":dict(Counter(r["structured_goal"]["task_type"] for r in rows))}
    write_json(output/"goal.schema.json",read_json(data/"goal.schema.json"))
    manifest={"source_manifest_sha256":sha256(data/"manifest.json"),"label_tier":"silver","human_approved":0,"splits":counts,
        "automatic_normalizations":dict(normalizations),"model_id":"Qwen/Qwen2.5-1.5B-Instruct",
        "model_revision":"989aa7980e4cf806f80c7fef2b1adb7bc71aa306","license":"Apache-2.0",
        "selection_split":"val","test_training_access":False,
        "files":{p.name:sha256(p) for p in output.glob("*") if p.is_file()}}
    write_json(output/"manifest.json",manifest)
    bundle=ROOT/("artifacts/model_rebuild/"+output.name+"_cloud_bundle.zip");bundle.parent.mkdir(parents=True,exist_ok=True)
    if bundle.exists():raise FileExistsError("Existing cloud bundle preserved")
    with zipfile.ZipFile(bundle,"w",zipfile.ZIP_DEFLATED) as z:
        for name in ["train.jsonl","val.jsonl","goal.schema.json","manifest.json"]:z.write(output/name,"data/"+name)
        for name in ["train_qwen_goals.py"]:z.write(ROOT/"scripts"/name,name)
        z.write(ROOT/"requirements-qwen-cloud.txt","requirements-qwen-cloud.txt")
    write_json(output/"cloud_bundle.json",{"path":str(bundle),"sha256":sha256(bundle),"test_included":False})
    print(json.dumps({"splits":counts,"normalizations":dict(normalizations),"bundle":str(bundle),"test_included":False}))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args();export(a.data.resolve(),a.output.resolve())
