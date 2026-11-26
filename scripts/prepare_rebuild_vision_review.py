"""Validate provisional image/label pairs and create blank human-review queues; never approve."""
import argparse,csv,json
from collections import Counter,defaultdict
from pathlib import Path
from PIL import Image,ImageDraw
from common import CLASSES,read_jsonl,write_json,sha256
from validate_datasets import validate_image_label

def prepare(data,output,report_path):
    records=read_jsonl(data/"proposals.jsonl");errors=[];hashes=defaultdict(list);counts={};domains=defaultdict(set)
    (output/"overlays_short").mkdir(parents=True,exist_ok=True)
    colors=["#ff453a","#00b7ff","#ffbf00","#c95aff","#2acb6b","#ff55bb"]
    for row in records:
        image=Path(row["image_path"]);label=Path(row["label_path"]);domains[row["domain_group"]].add(row["split"])
        if image.stem!=label.stem:errors.append(row["id"]+": image-label mismatch")
        errors.extend(row["id"]+": "+e for e in validate_image_label(image,label))
        if sha256(image)!=row["image_sha256"] or sha256(label)!=row["label_sha256"]:errors.append(row["id"]+": changed artifact")
        hashes[row["image_sha256"]].append(row["id"])
        c=counts.setdefault(row["split"],Counter())
        for a in row["annotations"]:c[CLASSES[a["class_id"]]]+=1
        im=Image.open(image).convert("RGB");canvas=Image.new("RGB",(im.width,im.height+30),"#10131a");canvas.paste(im,(0,30));draw=ImageDraw.Draw(canvas)
        for i,name in enumerate(CLASSES):draw.text((10+i*(im.width//6),8),name,fill=colors[i])
        for i,a in enumerate(row["annotations"]):
            x1,y1,x2,y2=a["bbox_xyxy"];draw.rectangle((x1,y1+30,x2,y2+30),outline=colors[a["class_id"]],width=2)
            draw.text((x1+1,y1+31),str(i),fill="white",stroke_width=1,stroke_fill="black")
        canvas.save(output/"overlays_short"/(row["id"]+".jpg"))
    if any(len(v)>1 for v in domains.values()):errors.append("Domain split leakage")
    queue=output/"human_review_queue.csv"
    # Never overwrite any reviewer edits in a prior queue.
    if not queue.exists():
        with queue.open("w",encoding="utf-8-sig",newline="") as stream:
            writer=csv.DictWriter(stream,fieldnames=["id","split","source_url","image_path","overlay_path","provisional_boxes","overlap_flags","reviewer","decision","corrected_annotations_json"])
            writer.writeheader()
            for row in records:writer.writerow({"id":row["id"],"split":row["split"],"source_url":row["source_url"],"image_path":row["image_path"],
                "overlay_path":str(output/"overlays_short"/(row["id"]+".jpg")),"provisional_boxes":len(row["annotations"]),"overlap_flags":len(row["overlap_review_flags"])})
    report={"images":len(records),"unique_image_sha256":len(hashes),"geometry_errors":errors,
        "exact_duplicate_image_groups":[v for v in hashes.values() if len(v)>1],
        "per_split_class_counts":{s:dict(c) for s,c in counts.items()},"domain_overlap":0 if all(len(v)==1 for v in domains.values()) else 1,
        "human_approved":0,"ready_for_training":False,"missing_classes":[name for name in CLASSES if not any(c[name] for c in counts.values())],
        "blockers":["Unreviewed proposals and incomplete controls; search text fields need annotation coverage","Missing TAB/MENU examples",
        "Exact duplicate and cross-split perceptual similarity flags require review; assignments must remain frozen"]}
    write_json(report_path,report);print(json.dumps(report))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--report",type=Path,required=True)
    a=p.parse_args();prepare(a.data.resolve(),a.output.resolve(),a.report.resolve())
