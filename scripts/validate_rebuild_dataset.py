"""Independent frozen-corpus checks; never trains or selects models."""
import argparse,json
from collections import Counter,defaultdict
from pathlib import Path
from common import read_json,read_jsonl,sha256,canonical,INTENTS,SLOTS,write_json
from prepare_nlp import bio
from rebuild_dataset import validate_goals

def verify(data):
    m=read_json(data/"manifest.json")
    for name,expected in m["file_hashes"].items():
        if sha256(data/name)!=expected:raise ValueError("Checksum mismatch: "+name)
    nlp=[];goals=[]
    for split in ["train","val","test"]:
        nr=read_jsonl(data/"nlp"/(split+".jsonl"));gr=read_jsonl(data/"goals"/(split+".jsonl"))
        if set(r["intent"] for r in nr)!=set(INTENTS):raise ValueError("Missing intent")
        for r in nr:
            if r["split"]!=split or r["label_tier"]!="silver" or r["review_status"]!="pending_review":raise ValueError("Invalid tier or split")
            aligned=bio(r)
            for key in ["tokens","token_offsets","bio_tags"]:
                if r[key]!=aligned[key]:raise ValueError("BIO alignment mismatch")
        validate_goals(gr);nlp+=nr;goals+=gr
    atomic_entities={r["id"]:r.get("entity_group") for r in nlp}
    groups=defaultdict(set);entities=defaultdict(set)
    for r in goals:
        groups[r["group_id"]].add(r["split"])
        entity=atomic_entities.get(r["id"])
        if r["id"].startswith("r1_g_"):entity="topic:"+r["structured_goal"]["search_topic"].casefold()
        if entity:entities[entity].add(r["split"])
    if any(len(v)>1 for v in groups.values()):raise ValueError("Group leakage")
    if any(len(v)>1 for v in entities.values()):raise ValueError("Generated entity leakage")
    if len({canonical(r["text"]) for r in goals})!=len(goals):raise ValueError("Duplicate text")
    vocab=read_json(data/"nlp/vocabulary.json")
    train_tokens={t.casefold() for r in nlp if r["split"]=="train" for t in r["tokens"]}
    if set(vocab)-{"<PAD>","<UNK>"}!=train_tokens:raise ValueError("Vocabulary was not fit only on training")
    if len(entities)<10:raise ValueError("Missing entity provenance")
    trainentities={key for key,splits in entities.items() if "train" in splits}
    if any("test" in entities[e] for e in trainentities):raise ValueError("Held-out task overlap")
    return {"passed":True,"instructions":len(goals),"atomic":len(nlp),"label_tiers":dict(Counter(r["label_tier"] for r in goals)),
        "human_approved":0,"exact_duplicates":0,"group_overlap":0,"generated_entity_overlap":0,"checked_entity_groups":len(entities),
        "BIO_alignment_errors":0,"goal_schema_errors":0,"training_only_vocabulary":True,
        "goal_task_types":{s:dict(Counter(r["structured_goal"]["task_type"] for r in goals if r["split"]==s)) for s in ["train","val","test"]}}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,required=True);p.add_argument("--report",type=Path,required=True);a=p.parse_args()
    result=verify(a.data);write_json(a.report,result);print(json.dumps(result))
