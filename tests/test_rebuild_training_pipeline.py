"""Leakage, annotation, comparison and approval safeguards for real rebuild artifacts."""
import copy,json,sys,zipfile
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"scripts"))
from common import INTENTS,read_json,read_jsonl
from rebuild_dataset import goal,action,GOAL_SCHEMA
from train_qwen_goals import valid_goal,input_data
from export_qwen_dataset import normalized
from train_rebuild_bilstm import encoded
from validate_rebuild_dataset import verify

def test_invalid_json_plan_cannot_omit_exact_approval():
    g=goal("dataset","explicit unit fixture",1,["csv"],download=True,
           steps=[action("identify_files"),action("request_approval","available"),action("download","approved"),action("verify_file","downloaded")])
    assert valid_goal(g,GOAL_SCHEMA)
    bad=copy.deepcopy(g);bad["required_confirmations"]=[]
    with pytest.raises(ValueError,match="confirmation"):valid_goal(bad,GOAL_SCHEMA)
    bad=copy.deepcopy(g);bad["ordered_actions"][2]["condition"]="always"
    with pytest.raises(ValueError,match="Unconditional"):valid_goal(bad,GOAL_SCHEMA)

def test_unsafe_and_ambiguous_goals_have_no_executable_actions():
    for kind,name in [("unsupported","refuse"),("clarification","clarify")]:
        g=goal(kind,steps=[action(name)])
        assert valid_goal(g,GOAL_SCHEMA)
        g["ordered_actions"].append(action("navigate",url="https://example.invalid"))
        with pytest.raises(ValueError,match="Unsafe"):valid_goal(g,GOAL_SCHEMA)

def test_cloud_runner_refuses_test_before_opening_it(tmp_path):
    with pytest.raises(ValueError,match="never reads test"):input_data(tmp_path,"test")

def test_one_download_is_separate_from_result_count():
    row={"text":"Find three datasets and prepare one CSV file for approval.",
         "structured_goal":goal("dataset","fixture",3,["csv"],download=True)}
    fixed=normalized(row)
    assert fixed["structured_goal"]["requested_result_count"]==3
    assert fixed["structured_goal"]["download_requirements"]["max_files"]==1
    assert row["structured_goal"]["download_requirements"]["max_files"]==3

def test_old_model_comparison_remaps_tokens_and_keeps_label_ids():
    rows=[{"text":"fixture unknown","tokens":["fixture","unknown"],"token_ids":[999,888],
           "intent":"SEARCH","bio_tags":["O","B-QUERY"],"intent_id":99,"slot_ids":[99,99]}]
    checkpoint={"vocabulary":{"<PAD>":0,"<UNK>":1,"fixture":2},"intent_to_id":{n:i for i,n in enumerate(INTENTS)},"slot_to_id":{"O":0,"B-QUERY":1}}
    result=encoded(rows,checkpoint)
    assert result[0]["token_ids"]==[2,1] and result[0]["intent_id"]==INTENTS.index("SEARCH")
    assert rows[0]["token_ids"]==[999,888]

def data_path():
    data=ROOT/"data/processed/rebuild_v4"
    if not (data/"manifest.json").is_file():pytest.skip("Versioned data artifact not present on this checkout")
    return data

def test_actual_frozen_dataset_quality_and_legacy_split_preservation():
    data=data_path();report=verify(data)
    assert report["instructions"]>=5000 and report["checked_entity_groups"]>0
    assert report["generated_entity_overlap"]==report["group_overlap"]==report["BIO_alignment_errors"]==0
    original={r["id"]:r["split"] for r in read_jsonl(ROOT/"data/processed/nlp/annotated_source.jsonl")}
    for split in ["train","val","test"]:
        for row in read_jsonl(data/"nlp"/(split+".jsonl")):
            if row["id"] in original:assert original[row["id"]]==split and split!="test"

def test_actual_cloud_bundle_contains_no_test_samples():
    path=ROOT/"artifacts/model_rebuild/qwen_rebuild_v4_cloud_bundle.zip"
    if not path.is_file():pytest.skip("Cloud bundle is a generated artifact")
    with zipfile.ZipFile(path) as z:
        assert not any("test" in n for n in z.namelist())
        training=[json.loads(s) for s in z.read("data/train.jsonl").decode().splitlines()]
        validation=[json.loads(s) for s in z.read("data/val.jsonl").decode().splitlines()]
        assert {r["id"] for r in training}.isdisjoint(r["id"] for r in validation)
        assert {r["group_id"] for r in training}.isdisjoint(r["group_id"] for r in validation)
        assert all(r["split"]=="train" and r["label_tier"]=="silver" for r in training)
        assert all(r["split"]=="val" for r in validation)
