"""Standalone reproducible QLoRA workflow. No model download until GPU preflight succeeds."""
import argparse,hashlib,json,os,random,sys,time
from pathlib import Path

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def load(path):return json.loads(Path(path).read_text(encoding="utf-8"))
def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,indent=2),encoding="utf-8")
def rows(path):return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]

def valid_goal(obj,schema):
    import jsonschema
    jsonschema.Draft202012Validator(schema).validate(obj)
    names=[s["action"] for s in obj["ordered_actions"]]
    if "download" in names:
        if "request_approval" not in names or names.index("request_approval")>names.index("download"):raise ValueError("Missing approval before download")
        if obj["required_confirmations"]!=["exact_url_and_destination"]:raise ValueError("Exact target confirmation missing")
        if any(s["condition"]!="approved" for s in obj["ordered_actions"] if s["action"]=="download"):raise ValueError("Unconditional download")
    if obj["task_type"] in ["unsupported","clarification"] and names not in [["refuse"],["clarify"]]:raise ValueError("Unsafe action in non-executable task")
    return obj

def input_data(folder,split):
    if split not in ["train","val"]:raise ValueError("Cloud training never reads test inputs")
    manifest=load(folder/"manifest.json");path=folder/(split+".jsonl")
    if sha(path)!=manifest["files"][path.name]:raise ValueError("Dataset checksum mismatch")
    if sha(folder/"goal.schema.json")!=manifest["files"]["goal.schema.json"]:raise ValueError("Changed schema")
    schema=load(folder/"goal.schema.json");data=rows(path)
    for row in data:
        if row["split"]!=split or row["label_tier"]!="silver":raise ValueError("Wrong split/tier")
        valid_goal(row["structured_goal"],schema)
    return data,manifest,schema

def gpu_probe():
    import torch
    result={"torch":str(torch.__version__),"cuda_available":torch.cuda.is_available(),"cuda_build":torch.version.cuda}
    if not torch.cuda.is_available():return {**result,"suitable":False,"reason":"CPU-only environment; use free Linux GPU runtime"}
    props=torch.cuda.get_device_properties(0);x=torch.ones((128,128),device="cuda");y=x@x;torch.cuda.synchronize()
    result.update(device=props.name,vram_bytes=props.total_memory,matmul_passed=bool((y==128).all().item()),suitable=props.total_memory>=8*1024**3)
    del x,y
    if not result["suitable"]:result["reason"]="Workflow requires at least 8 GiB VRAM; lower-memory setup is not verified"
    return result

def prompt(row,schema):
    system="Convert the browser instruction into one JSON goal matching this schema. No prose, code or invented results. Unknown or unsafe requests require clarification/refusal. Downloads require exact URL and destination confirmation. Schema: "+json.dumps(schema,separators=(",",":"))
    return [{"role":"system","content":system},{"role":"user","content":row["text"]}]

def evaluate(model,tokenizer,data,schema,output,limit,device):
    import torch
    predictions=[];valid=exact=coverage=0;cohorts={}
    for row in data[:limit]:
        encoded=tokenizer.apply_chat_template(prompt(row,schema),add_generation_prompt=True,return_tensors="pt").to(device)
        started=time.perf_counter()
        with torch.inference_mode():generated=model.generate(encoded,max_new_tokens=1024,do_sample=False,pad_token_id=tokenizer.pad_token_id)
        text=tokenizer.decode(generated[0,encoded.shape[-1]:],skip_special_tokens=True)
        prediction=None;error=None
        try:prediction=valid_goal(json.loads(text),schema);valid+=1
        except Exception as exc:error=type(exc).__name__+": "+str(exc)
        expected=row["structured_goal"]
        same=prediction==expected;exact+=same
        covered=bool(prediction and [s["action"] for s in prediction["ordered_actions"]]==[s["action"] for s in expected["ordered_actions"]]);coverage+=covered
        cohort=cohorts.setdefault(expected["task_type"],{"records":0,"valid":0,"exact":0,"ordered_action_match":0})
        cohort["records"]+=1;cohort["valid"]+=prediction is not None;cohort["exact"]+=same;cohort["ordered_action_match"]+=covered
        predictions.append({"id":row["id"],"raw_output":text,"prediction":prediction,"validation_error":error,"exact_match":same,"ordered_action_match":covered,"seconds":time.perf_counter()-started})
    n=len(predictions)
    report={"split":"val","labels":"silver","records":n,"json_schema_validity":valid/max(1,n),"goal_exact_match":exact/max(1,n),
            "ordered_action_match":coverage/max(1,n),"cohorts":cohorts,"predictions":predictions}
    save(output,report);return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--data",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--stage",choices=["check","base","train","adapter"],required=True)
    p.add_argument("--resume",default=None);p.add_argument("--eval-limit",type=int,default=128);p.add_argument("--epochs",type=float,default=3);p.add_argument("--max-steps",type=int,default=-1)
    a=p.parse_args();train,manifest,schema=input_data(a.data,"train");validation,_,_=input_data(a.data,"val")
    if {r["group_id"] for r in train}&{r["group_id"] for r in validation}:raise ValueError("Family leakage")
    # Balanced, frozen evaluation IDs across task categories; never use test.
    selected=[];groups={}
    for row in validation:groups.setdefault(row["structured_goal"]["task_type"],[]).append(row)
    while groups and len(selected)<a.eval_limit:
        for kind in list(groups):
            selected.append(groups[kind].pop(0))
            if not groups[kind]:del groups[kind]
            if len(selected)>=a.eval_limit:break
    probe=gpu_probe()
    a.output.mkdir(parents=True,exist_ok=True);save(a.output/"hardware.json",probe)
    if a.stage=="check":print(json.dumps({"dataset_valid":True,"train":len(train),"val":len(validation),"hardware":probe}));return
    if not probe["suitable"]:raise RuntimeError(probe["reason"])
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig
    model_id=manifest["model_id"];revision=manifest["model_revision"]
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    tokenizer=AutoTokenizer.from_pretrained(model_id,revision=revision,trust_remote_code=False)
    if tokenizer.pad_token is None:tokenizer.pad_token=tokenizer.eos_token
    quant=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=dtype)
    model=AutoModelForCausalLM.from_pretrained(model_id,revision=revision,quantization_config=quant,device_map={"":0},torch_dtype=dtype,trust_remote_code=False)
    model.config.use_cache=False
    if a.stage=="base":
        target=a.output/"base_val.json"
        if target.exists():raise FileExistsError("Preserve base evaluation")
        evaluate(model,tokenizer,selected,schema,target,len(selected),model.device);return
    if a.stage=="adapter":
        from peft import PeftModel
        model=PeftModel.from_pretrained(model,a.output/"adapter",is_trainable=False)
        target=a.output/"adapter_val.json"
        if target.exists():raise FileExistsError("Preserve adapter evaluation")
        evaluate(model,tokenizer,selected,schema,target,len(selected),model.device);return
    if not (a.output/"base_val.json").is_file():raise ValueError("Run --stage base before fine-tuning")
    if (a.output/"adapter").exists() and not a.resume:raise FileExistsError("Existing adapter preserved; use resume checkpoint")
    from peft import LoraConfig,prepare_model_for_kbit_training
    from trl import SFTConfig,SFTTrainer
    from datasets import Dataset
    from transformers import EarlyStoppingCallback
    model=prepare_model_for_kbit_training(model)
    def convert(items):
        converted=[]
        for row in items:
            messages=prompt(row,schema);completion=[{"role":"assistant","content":json.dumps(row["structured_goal"],separators=(",",":"))}]
            length=len(tokenizer.apply_chat_template(messages+completion,tokenize=True))
            if length>2048:raise ValueError("Training record exceeds context; refusing silent truncation: "+row["id"])
            converted.append({"prompt":messages,"completion":completion})
        return Dataset.from_list(converted)
    cfg=SFTConfig(output_dir=str(a.output/"checkpoints"),max_length=2048,completion_only_loss=True,packing=False,
        num_train_epochs=a.epochs,max_steps=a.max_steps,per_device_train_batch_size=1,per_device_eval_batch_size=1,gradient_accumulation_steps=16,
        learning_rate=2e-4,warmup_ratio=.03,lr_scheduler_type="cosine",gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant":False},fp16=dtype==torch.float16,bf16=dtype==torch.bfloat16,
        eval_strategy="steps",eval_steps=25,save_steps=25,save_total_limit=2,logging_steps=5,
        load_best_model_at_end=True,metric_for_best_model="eval_loss",greater_is_better=False,report_to="none",seed=20261126)
    lora=LoraConfig(r=16,lora_alpha=32,lora_dropout=.05,bias="none",task_type="CAUSAL_LM",
        target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"])
    trainer=SFTTrainer(model=model,args=cfg,train_dataset=convert(train),eval_dataset=convert(validation),
        processing_class=tokenizer,peft_config=lora,callbacks=[EarlyStoppingCallback(early_stopping_patience=2)])
    torch.cuda.reset_peak_memory_stats()
    started=time.perf_counter();result=trainer.train(resume_from_checkpoint=a.resume)
    trainer.save_model(str(a.output/"adapter"));tokenizer.save_pretrained(str(a.output/"adapter"))
    report={"status":"actual_training_completed","base_model":model_id,"revision":revision,"dataset_manifest_sha256":sha(a.data/"manifest.json"),
        "training_seconds":time.perf_counter()-started,"train_metrics":result.metrics,"peak_vram_bytes":torch.cuda.max_memory_allocated(),
        "selection":"validation loss only; test not loaded","trainer_history":trainer.state.log_history,
        "files":{p.relative_to(a.output).as_posix():sha(p) for p in (a.output/"adapter").rglob("*") if p.is_file()}}
    save(a.output/"training_report.json",report)
    print(json.dumps({k:v for k,v in report.items() if k not in ["trainer_history","files"]}))
if __name__=="__main__":main()
