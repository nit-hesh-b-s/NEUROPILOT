"""Small domain-disjoint licensed public screenshot batch; every box remains a silver proposal."""
import argparse,json,math,re,time,urllib.request,urllib.error,urllib.robotparser
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlparse,urljoin
from PIL import Image
import imagehash
from common import ROOT,CLASSES,read_json,write_json,write_jsonl,sha256,utcnow
from propose_visual_labels import propose
from collect_screenshots import make_overlay
from download_webui import to_yolo
AGENT="NeuroPilot-Academic-DatasetPreparation/1.0"

def policy(source):
    url=source["pages"][0];parsed=urlparse(url);robots=parsed.scheme+"://"+parsed.netloc+"/robots.txt"
    try:
        with urllib.request.urlopen(urllib.request.Request(robots,headers={"User-Agent":AGENT}),timeout=12) as response:
            text=response.read(256000).decode("utf-8",errors="replace")
        rp=urllib.robotparser.RobotFileParser();rp.parse(text.splitlines())
        return rp,{"url":robots,"status":"checked","sha256":__import__("hashlib").sha256(text.encode()).hexdigest()}
    except urllib.error.HTTPError as exc:
        if exc.code==404:return None,{"url":robots,"status":"not_defined_404"}
        raise

def overlap(a,b):
    x1,y1,x2,y2=a;u1,v1,u2,v2=b
    inter=max(0,min(x2,u2)-max(x1,u1))*max(0,min(y2,v2)-max(y1,v1))
    return inter/max(1,(x2-x1)*(y2-y1)+(u2-u1)*(v2-v1)-inter)

def collect(output):
    if output.exists():raise FileExistsError("Preserve prior visual collection")
    sources=read_json(ROOT/"configs/rebuild_visual_sources.json")
    assignments={}
    for s in sources:
        if s["domain_group"] in assignments and assignments[s["domain_group"]]!=s["split"]:raise ValueError("Domain split leakage")
        assignments[s["domain_group"]]=s["split"]
    output.mkdir(parents=True);records=[];failures=[];policies={}
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome",headless=True)
        for source in sources:
            try:
                rp,evidence=policy(source);policies[source["id"]]=evidence
            except Exception as exc:
                failures.append({"source":source["id"],"stage":"robots","error":str(exc)});continue
            for pi,url in enumerate(source["pages"]):
                if rp and not rp.can_fetch(AGENT,url):
                    failures.append({"url":url,"stage":"robots","error":"Disallowed by robots policy"});continue
                for width,height in [(1280,800),(1600,1000)]:
                    context=browser.new_context(viewport={"width":width,"height":height},device_scale_factor=1,accept_downloads=False,user_agent=AGENT)
                    page=context.new_page()
                    try:
                        response=page.goto(url,wait_until="domcontentloaded",timeout=25000)
                        if not response or response.status!=200:raise ValueError("HTTP "+str(response.status if response else None))
                        host=urlparse(page.url).hostname or ""
                        if host!=source["domain_group"] and not host.endswith("."+source["domain_group"]):raise ValueError("Off-domain redirect; skipped")
                        page.wait_for_timeout(1000)
                        text=page.locator("body").inner_text()[:4000]
                        if re.search(r"verify you are human|access denied|unusual traffic|complete.*captcha",text,re.I):raise ValueError("Access restriction; skipped")
                        for scroll in [0,550]:
                            page.evaluate("(y)=>scrollTo(0,y)",scroll);page.wait_for_timeout(200)
                            ident=f"rv1_{source['id']}_{pi}_{width}_{scroll}"
                            image=output/"images"/(ident+".png");image.parent.mkdir(exist_ok=True)
                            annotations=propose(page);verified_downloads=0
                            for i,a in enumerate(annotations):
                                href=a.get("href") or "";full=urljoin(page.url,href)
                                if a["class_id"]==2 and re.search(r"\.(pdf|zip|csv|docx|json|parquet)(?:[?#]|$)",full,re.I):
                                    try:
                                        head=context.request.head(full,timeout=5000)
                                        mime=head.headers.get("content-type","")
                                        if head.status==200 and any(t in mime for t in ["application/pdf","application/zip","text/csv","application/json","application/octet-stream","application/vnd"]):
                                            a["class_id"]=5;a["download_target_verification"]={"url":full,"head_status":head.status,"content_type":mime};verified_downloads+=1
                                    except Exception as exc:a["file_target_uncertain"]=str(exc)[:200]
                                a.update(annotation_id=ident+"_box"+str(i),label_tier="silver",review_status="needs_review")
                            page.screenshot(path=str(image),animations="disabled")
                            with Image.open(image) as im:w,h=im.size;dh=str(imagehash.dhash(im))
                            label=output/"provisional_yolo"/"labels"/source["split"]/(ident+".txt");label.parent.mkdir(parents=True,exist_ok=True)
                            lines=[]
                            for a in annotations:
                                box=to_yolo(a["bbox_xyxy"],w,h);a["yolo"]=box
                                if a["class_id"] not in range(6):raise ValueError("Changed class IDs")
                                lines.append(str(a["class_id"])+" "+" ".join(f"{x:.8f}" for x in box))
                            label.write_text("\n".join(lines)+"\n",encoding="utf-8")
                            issues=[{"a":a["annotation_id"],"b":b["annotation_id"],"iou":overlap(a["bbox_xyxy"],b["bbox_xyxy"])}
                                    for i,a in enumerate(annotations) for b in annotations[i+1:] if overlap(a["bbox_xyxy"],b["bbox_xyxy"])>.7]
                            overlay=output/"overlays"/(ident+".jpg");make_overlay(image,annotations,overlay)
                            row={"id":ident,"image_path":str(image),"label_path":str(label),"overlay_path":str(overlay),"source_url":page.url,
                                "source_type":"external_website","domain_group":source["domain_group"],"split":source["split"],
                                "width":w,"height":h,"image_sha256":sha256(image),"dhash":dh,"label_sha256":sha256(label),
                                "annotations":annotations,"label_tier":"silver","review_status":"needs_review","human_approved":False,
                                "license":source["license"],"license_url":source["license_url"],"captured_at":utcnow(),"browser_version":browser.version,
                                "overlap_review_flags":issues,"verified_file_targets":verified_downloads,
                                "completeness":"Unverified; visible DOM proposals omit tiny/occluded/unrecognized controls"}
                            records.append(row);write_jsonl(output/"proposals.jsonl",records)
                        print("Captured "+source["id"]+" "+str(pi)+" "+str(width),flush=True)
                    except Exception as exc:failures.append({"url":url,"width":width,"stage":"capture","error":type(exc).__name__+": "+str(exc)})
                    finally:context.close()
        browser.close()
    near=[]
    for i,a in enumerate(records):
        for b in records[i+1:]:
            if a["split"]!=b["split"] and imagehash.hex_to_hash(a["dhash"])-imagehash.hex_to_hash(b["dhash"])<=6:
                near.append({"a":a["id"],"b":b["id"]})
    counts=Counter(CLASSES[a["class_id"]] for r in records for a in r["annotations"])
    report={"images":len(records),"provisional_boxes":sum(counts.values()),"class_counts":dict(counts),"splits":dict(Counter(r["split"] for r in records)),
        "domain_assignments":assignments,"source_projects":sorted({r["id"].split("_")[1] for r in records}),
        "human_approved_images":0,"human_approved_boxes":0,"ready_for_training":False,"YOLO_training_started":False,
        "missing_classes":[n for n in CLASSES if counts[n]==0],"cross_split_near_duplicates":near,
        "policies":policies,"failures":failures,"blocked_on":"Human completeness/semantic review, gold evaluation, broader layout/class coverage; do not merge into approved data",
        "source_config_sha256":sha256(ROOT/"configs/rebuild_visual_sources.json")}
    write_json(output/"manifest.json",report);print(json.dumps(report),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);a=p.parse_args();collect(a.output.resolve())
