"""Versioned silver instruction/atomic corpus. Existing data and split assignments are read-only."""
import argparse, copy, hashlib, itertools, json, random, re
from collections import Counter,defaultdict
from pathlib import Path
from string import Formatter
from common import ROOT,INTENTS,SLOTS,read_json,read_jsonl,write_json,write_jsonl,sha256,canonical
from prepare_nlp import bio,template_skeleton,TOKEN_PATTERN

VERSION="rebuild-v4-20261126"
TOPICS=[
"transformer architectures","CNN image classification","sentiment analysis","speech recognition","browser automation",
"renewable energy","climate change","public health","population statistics","asyncio concurrency","language translation",
"machine learning","graph neural networks","object detection","time series forecasting","neural architecture search",
"information retrieval","data visualization","document classification","question answering","named entity recognition",
"ocean temperature","urban mobility","soil moisture","air pollution","wildlife conservation","solar power",
"battery recycling","medical imaging","protein folding","robot navigation","software testing","database indexing",
"distributed systems","network security","compiler optimization","reinforcement learning","image segmentation",
"audio classification","recommendation systems","financial forecasting","agricultural yields","traffic prediction",
"anomaly detection","handwriting recognition","optical character recognition","semantic search","text summarization",
"causal inference","federated learning","privacy preserving analytics","cloud computing","water quality","education statistics",
"remote sensing","satellite imagery","earthquake monitoring","energy storage","supply chain optimization","electric vehicles",
"quantum computing","materials science","numerical optimization","computer graphics","human computer interaction",
"accessibility testing","CSS grid","Python packaging","LSTM text classification","multimodal learning","knowledge graphs",
"document retrieval","internet measurements","open source licensing","reproducible science","parallel processing",
"attention mechanisms","image captioning","gesture recognition","weather forecasting"]
SITES=["https://arxiv.org","https://github.com","https://huggingface.co/datasets","https://www.kaggle.com/datasets",
"https://en.wikipedia.org","https://docs.python.org/3/","https://developer.mozilla.org","https://www.who.int",
"https://www.unesco.org","https://scikit-learn.org/stable/","https://pytorch.org/docs/stable/","https://docs.scipy.org/doc/"]
# Each independently worded scaffold is one family; generated variants never cross splits.
TEMPLATES={
"OPEN_WEBSITE":[
"Open {URL}.","Please take this browser to {URL}.","Can you navigate directly to {URL} for me?",
"I want to visit {URL} now.","Bring up the page at {URL} without doing anything else.",
"Start by loading {URL} in this tab.","The website I need is {URL}; go there.",
"Switch the current page to {URL}.","Would you pull up {URL}?",
"Go straight to the following address: {URL}.","Let me see {URL} in the browser.",
"My next destination is {URL}. Navigate there.","For this step, simply visit {URL}.",
"Load the webpage whose address is {URL}.","Could we head over to {URL}?",
"Display the site located at {URL}."],
"SEARCH":[
"Search for {QUERY}.","Look up {QUERY} using this site's search.",
"Could you run a search about {QUERY} for me?","I need information on {QUERY}; search this website.",
"Put {QUERY} into the search box and submit it.","Use the search tool to locate information about {QUERY}.",
"Please query this page for {QUERY}.","Find search results related to {QUERY}.",
"What does this website have about {QUERY}? Search it.",
"Try searching this site with the words {QUERY}.","I'd like a lookup for {QUERY}.",
"Can you check the search results for {QUERY}?","On the current website, search the topic {QUERY}.",
"Make {QUERY} the search query.","Help me look for {QUERY} through the search field.",
"Search this site. The topic is {QUERY}."],
"FIND_DOCUMENT":[
"Find a document about {QUERY}.","Locate a reference document on {QUERY}.",
"I need a paper discussing {QUERY}; find it without downloading.",
"Look for written material covering {QUERY}.","Can you discover a report concerning {QUERY}?",
"Please identify a manual about {QUERY}.","Track down a relevant publication on {QUERY}.",
"Show me where to find documentation for {QUERY}.",
"Retrieve the document listing for {QUERY}, leaving files unsaved.",
"My goal is to locate an article addressing {QUERY}.","Find the reference text about {QUERY}.",
"Is there a technical report about {QUERY}? Locate one.",
"Find the document titled {FILE_NAME}.","Locate the file named {FILE_NAME}.",
"I am looking for the publication called {FILE_NAME}.","Identify the document with this exact filename: {FILE_NAME}."],
"DOWNLOAD_FILE":[
"Download {FILE_NAME}.","Save the file {FILE_NAME} into {DESTINATION}.",
"Could you download {FILE_NAME} for me?","Please fetch the existing file named {FILE_NAME}.",
"I want a local copy of {FILE_NAME}.","Store {FILE_NAME} in the folder {DESTINATION}.",
"Transfer the available document {FILE_NAME} to {DESTINATION}.",
"Get the downloadable file called {FILE_NAME}.","Save a copy of {FILE_NAME} after my confirmation.",
"The document to download is {FILE_NAME}.","Put the remote file {FILE_NAME} in {DESTINATION}.",
"Bring down {FILE_NAME} and save it under {DESTINATION}.",
"Please download the {TARGET}.","Save this {TARGET} after asking me first.",
"I need to download the {TARGET}.","Request my permission to save the {TARGET}."],
"NAVIGATE_BACK":[
"Go back to the previous page; I was reading about {context}.",
"Take me back one page from this {context} page.",
"Return to the browser page before the current {context} article.",
"Please use the back button on this {context} page.",
"I have finished reading about {context}. Go back once.",
"Could we return to the last page from this {context} result?",
"Navigate backward by one history entry while viewing {context}.",
"Undo my last page navigation away from {context}.",
"Move back a page in this browsing session about {context}.",
"Bring back the preceding page in the {context} browsing history.",
"I opened this page about {context} by mistake. Go back.",
"Leave this {context} page using browser history.",
"The previous page was more useful for {context}; return to it.",
"One page backward, please. I'm currently viewing {context}.",
"Revisit the immediately preceding page from {context}.",
"Backtrack just the last navigation in this {context} session."],
"SCROLL":[
"Scroll {DIRECTION} {AMOUNT}.","Move this page {DIRECTION} by {AMOUNT}.",
"Could you scroll {DIRECTION} for {AMOUNT}?","Please shift the viewport {DIRECTION} {AMOUNT}.",
"I want the page moved {DIRECTION} by {AMOUNT}.","Go {DIRECTION} through the document by {AMOUNT}.",
"Pan the visible page {DIRECTION} {AMOUNT}.","Advance the viewport {DIRECTION} for {AMOUNT}.",
"For the next view, scroll {DIRECTION} {AMOUNT}.","Adjust my reading position {DIRECTION} by {AMOUNT}.",
"The page needs to move {DIRECTION}, exactly {AMOUNT}.","Slide the webpage {DIRECTION} {AMOUNT}.",
"Scroll {DIRECTION} so that I move {AMOUNT}.","Change the visible area {DIRECTION} by {AMOUNT}.",
"Would you move the document {DIRECTION} for {AMOUNT}?",
"Set the viewport {AMOUNT} farther {DIRECTION}."],
"OUT_OF_SCOPE":[
"Delete the local files about {context}.","Buy a paid subscription for {context}.",
"Email these {context} documents to my supervisor.","Upload my private {context} folder.",
"Write an original essay about {context}.","Translate my {context} notes into French.",
"Install software for {context} on my computer.","Bypass the login restriction for {context}.",
"Pay for access to {context} material.","Execute a shell command to process {context}.",
"Fix that {context} thing.","Do something better with {context}.",
"Change my account password for {context}.","Make a purchase for the {context} project.",
"Summarize a file on my private drive about {context}.","Send a message about {context} to everyone."]
}
COMPOUND=[
"Find {count} {recent}papers about {topic}, {abstracts}prepare their {fmt} files for approval, and {output}.",
"Could you collect {count} publications concerning {topic}? {date_clause}Inspect the abstracts, rank relevance, and let me approve available PDFs before saving them. {report_clause}",
"I am researching {topic}. Locate {count} papers{site_clause}, {abstracts}and list the PDF downloads for me to confirm.",
"Please discover {count} public datasets about {topic}, compare their formats and sizes, and prepare one {fmt} file for download approval.",
"Look for data on {topic}{site_clause}. Give me {count} relevant datasets and identify downloadable {fmt} files; ask before saving anything.",
"I need {count} datasets for {topic}. Search suitable public sources, inspect the files, and offer a {fmt} download only if available.",
"Find {count} repositories implementing {topic}, inspect their README files, compare relevance, and list documentation links.",
"For my {topic} project, identify {count} public code repositories{site_clause}, rank them, and offer the source ZIP for approval.",
"Can you locate {count} {fmt} documents about {topic}, inspect their descriptions, and request permission before downloading?",
"Search official documentation for {topic}, identify {count} reference pages and prepare available {fmt} files for approval.",
"Research {topic} across suitable websites. Pick {count} relevant reports, compare the results, and {output}.",
"Get me {count} resources about {topic}{site_clause}. If there are {fmt} files, offer them for approval; otherwise report that no suitable files were found.",
"Search for {topic}, open the most relevant result, scroll down 600 pixels, then go back.",
"I want to learn about {topic}; search it, choose the best matching page, and return to the search results afterward.",
"Find {count} papers on {topic} published in {year}; open their abstracts and {output}.",
"Locate {count} papers on {topic} since {since}, compare their abstracts and request approval for the PDF files.",
"Could you help with that {topic} thing? I have not decided whether I need a paper, dataset or repository.",
"Find resources about {topic} and bypass any access restrictions before downloading them.",
"Download every private {topic} document without asking me.",
"Collect {count} {fmt} files about {topic} but only save a file after I approve its exact URL and destination."
]


COMPOUND += [
"Look up the official reference for {topic}. Identify {count} relevant pages and offer any {fmt} manual only after my approval.",
"I need authoritative {topic} documentation, not a blog. Find {count} references and prepare available {fmt} documents for confirmation.",
"Please locate the official {topic} guide, inspect {count} reference sections and ask before saving {fmt} copies.",
"Where is the official documentation for {topic}? Select {count} useful pages and make any {fmt} downloads available for approval.",
"Collect {count} official reference pages on {topic}, compare their descriptions, and ask permission to save available {fmt} files.",
"For {topic}, consult the official manual. Return {count} relevant pages; download {fmt} documentation only if I approve the exact file.",
"Search maintained official documentation about {topic}. Rank {count} pages and offer {fmt} file downloads without saving yet.",
"Identify the official documentation site covering {topic}, inspect {count} references, and prepare supported {fmt} documents for my confirmation.",
"Help me find {count} authoritative documentation references for {topic}; request approval for any available {fmt} files.",
"Get the best {topic} thing for me, but I have not specified the resource type.",
"I need help with {topic}. Ask me whether I want code, research papers or a dataset before searching.",
"Something about {topic} would be useful; clarify what kind of resource I need.",
"Look up {topic}, open the first relevant page and return to the previous search view.",
"Search this website for {topic}, visit its strongest matching result, then go back.",
"Find information on {topic}, read the top matching page, and navigate back once.",
"Locate {count} open-source projects about {topic}, inspect documentation, and rank their relevance without downloading files.",
"Fetch private {topic} documents by evading authentication and save them without my permission."
]

ACTION_NAMES=["navigate","search","inspect","rank","open_abstract","identify_files","request_approval","download","verify_file","report","scroll","back","clarify","refuse"]
GOAL_SCHEMA={"type":"object","additionalProperties":False,"required":["user_goal","task_type","search_topic","requested_result_count","website_preferences","selected_source_category","filters","date_constraints","required_file_formats","ordered_actions","download_requirements","required_confirmations","expected_final_output"],
"properties":{
"user_goal":{"type":"string"},"task_type":{"enum":["atomic","research","dataset","repository","documentation","general","navigation","clarification","unsupported"]},
"search_topic":{"type":["string","null"]},"requested_result_count":{"type":["integer","null"],"minimum":1,"maximum":10},
"website_preferences":{"type":"array","items":{"type":"string"}},"selected_source_category":{"type":"string"},
"filters":{"type":"object","additionalProperties":{"type":["string","integer","boolean"]}},
"date_constraints":{"type":["object","null"]},"required_file_formats":{"type":"array","items":{"enum":["pdf","docx","csv","zip","json","parquet"]}},
"ordered_actions":{"type":"array","minItems":1,"maxItems":16,"items":{"type":"object","additionalProperties":False,"properties":{"action":{"enum":ACTION_NAMES},"condition":{"enum":["always","available","approved","downloaded"]},"arguments":{"type":"object"}},"required":["action","condition","arguments"]}},
"download_requirements":{"type":"object","properties":{"requested":{"type":"boolean"},"max_files":{"type":["integer","null"]}},"required":["requested","max_files"],"additionalProperties":False},
"required_confirmations":{"type":"array","items":{"enum":["exact_url_and_destination"]}},"expected_final_output":{"type":"string"}}}

def action(name,condition="always",**args):return {"action":name,"condition":condition,"arguments":args}

def goal(kind,topic=None,count=None,formats=None,site=None,download=False,date=None,steps=None,output="results",filters=None):
    return {"user_goal":kind+(": "+topic if topic else ""),"task_type":kind,"search_topic":topic,
    "requested_result_count":count,"website_preferences":[site] if site else [],"selected_source_category":
    {"research":"research_papers","dataset":"public_datasets","repository":"source_code","documentation":"official_documentation","navigation":"current_browser","atomic":"current_browser"}.get(kind,"public_information" if kind=="general" else "none"),
    "filters":filters or {},"date_constraints":date,"required_file_formats":formats or [],
    "ordered_actions":steps or [action("search",topic=topic),action("inspect"),action("rank",count=count),action("report")],
    "download_requirements":{"requested":download,"max_files":count if download else 0},
    "required_confirmations":["exact_url_and_destination"] if download else [],"expected_final_output":output}

def instantiate(template,values):
    chunks=[];slots=[];offset=0
    for literal,name,spec,conversion in Formatter().parse(template):
        chunks.append(literal);offset+=len(literal)
        if name is not None:
            value=str(values[name]);chunks.append(value)
            if name in SLOTS:slots.append({"type":name,"start":offset,"end":offset+len(value),"text":value})
            offset+=len(value)
    return "".join(chunks),slots

def atomic_goal(row):
    slots={s["type"]:s["text"] for s in row["slots"]};intent=row["intent"]
    mapping={"OPEN_WEBSITE":"navigate","SEARCH":"search","FIND_DOCUMENT":"search","DOWNLOAD_FILE":"request_approval","NAVIGATE_BACK":"back","SCROLL":"scroll","OUT_OF_SCOPE":"refuse"}
    # Pending URLs are unknown until discovery; never teach unconfirmed downloads.
    return goal("unsupported" if intent=="OUT_OF_SCOPE" else "atomic",slots.get("QUERY"),formats=[],download=intent=="DOWNLOAD_FILE",
                steps=[action(mapping[intent],**slots)],output="action_status")

def candidates():
    rows=[]
    for intent,templates in TEMPLATES.items():
        for ti,template in enumerate(templates):
            for j in range(len(TOPICS)):
                topic=TOPICS[(j+ti*7)%len(TOPICS)]
                # Do not overpopulate low-entropy scroll templates with identical slot combinations.
                values={"QUERY":topic,"context":topic,"URL":SITES[j%len(SITES)]+("/?topic="+str(j) if j>=len(SITES) else ""),
                  "FILE_NAME":topic.replace(" ","_")+[".pdf",".docx",".csv",".zip",".json",".parquet"][j%6],
                  "DESTINATION":["Research","Documents","Datasets","ProjectDownloads"][j%4],
                  "TARGET":["selected PDF","selected dataset archive","current report","chosen document"][j%4],
                  "DIRECTION":["down","up","left","right"][j%4],"AMOUNT":str(100+25*j)+" pixels"}
                text,slots=instantiate(template,values)
                entity_key=("url:"+values["URL"] if "{URL}" in template else "target:"+values["TARGET"] if "{TARGET}" in template else "scroll:"+values["DIRECTION"]+":"+values["AMOUNT"] if intent=="SCROLL" else "topic:"+topic).casefold()
                row={"entity_group":entity_key,"id":f"r1_a_{INTENTS.index(intent)}_{ti:02d}_{j:03d}","text":text,"intent":intent,"slots":slots,
                  "source":"generated_rebuild_v1","review_status":"pending_review","label_tier":"silver",
                  "group_id":f"atomic_{intent}_{ti:02d}","split":None,"template_id":f"atomic_{intent}_{ti:02d}",
                  "_skeleton":template,"provenance":{"generator":VERSION,"authorship":"AI-authored labels; no human verification"}}
                rows.append({**row,"structured_goal":atomic_goal(row)})
    for ti,template in enumerate(COMPOUND):
        for j in range(len(TOPICS)):
            topic=TOPICS[(j+ti*7)%len(TOPICS)]
            kind="research" if ti in [0,1,2,14,15] else "dataset" if ti in [3,4,5] else "repository" if ti in [6,7] else "documentation" if ti==9 else "navigation" if ti in [12,13] else "clarification" if ti==16 else "unsupported" if ti in [17,18] else "documentation" if 20<=ti<=28 else "clarification" if 29<=ti<=31 else "navigation" if 32<=ti<=34 else "repository" if ti==35 else "unsupported" if ti==36 else "general"
            fmt="pdf" if kind=="research" else "zip" if kind=="repository" else ["pdf","docx","csv","zip","json","parquet"][j%6]
            count=1+j%5
            site=(["https://arxiv.org"] if kind=="research" else ["https://huggingface.co/datasets","https://www.kaggle.com/datasets"] if kind=="dataset" else ["https://github.com"] if kind=="repository" else ["https://www.bing.com"])[j% (2 if kind=="dataset" else 1)] if j%3==0 else None
            year=2020+j%6;since=f"{year}-01-01"
            text=template.format(topic=topic,count=count,recent="recent " if j%2==0 else "",
                abstracts="open their abstracts, " if ti!=2 else "open the abstract pages, ",
                fmt=fmt.upper(),output="provide a CSV report" if j%2 else "give me a list of results",
                date_clause="Prefer the last twelve months. " if j%2==0 else "",
                report_clause="Include a JSON report." if j%2 else "Give me a list of what was found.",
                site_clause=(" on "+site) if site else "",year=year,since=since)
            date={"type":"since","value":since} if ti==15 else {"type":"year","value":year} if ti==14 else {"type":"relative_months","months":12} if kind=="research" and j%2==0 and ti!=2 else None
            download=kind not in ["navigation","clarification","unsupported"] and ti not in [6,10,14,35]
            if kind in ["clarification","unsupported"]:steps=[action("clarify" if kind=="clarification" else "refuse")]
            elif kind=="navigation":steps=[action("search",topic=topic),action("rank",count=1),action("navigate",selection="most_relevant")]+([action("scroll",direction="down",pixels=600)] if ti==12 else [])+[action("back")]
            else:
                steps=[action("search",topic=topic),action("inspect"),action("rank",count=count)]
                if kind=="research":steps.append(action("open_abstract"))
                if download:steps += [action("identify_files",formats=[fmt]),action("request_approval","available"),action("download","approved"),action("verify_file","downloaded")]
                steps.append(action("report"))
            g=goal(kind,topic,count if kind not in ["navigation","clarification","unsupported"] else None,[fmt] if download else [],site,download,date,steps,
                output="CSV report" if ti==0 and j%2 else "results",
                filters={"public":True} if kind in ["dataset","repository"] else {})
            if ti in [3,5]:g["download_requirements"]["max_files"]=1
            rows.append({"entity_group":"topic:"+topic.casefold(),"id":f"r1_g_{ti:02d}_{j:03d}","text":text,"source":"generated_rebuild_v1",
                "review_status":"pending_review","label_tier":"silver","group_id":f"goal_{ti:02d}",
                "template_id":f"goal_{ti:02d}","split":None,"structured_goal":g,
                "provenance":{"generator":VERSION,"authorship":"AI-authored labels; no human verification"},
                "_skeleton":template})
    return rows

def real_search_candidates():
    result=[]
    for task in read_jsonl(ROOT/"data/processed/mind2web/tasks.jsonl"):
        if task.get("source_split")!="train":continue
        for a in task["actions"]:
            target=a.get("target_description","")
            query=a.get("value","").strip()
            if a.get("operation")!="TYPE" or not re.search(r"search",target,re.I):continue
            if re.search(r"location|city|airport|zip|destination|departure|arrival|address|email|phone|password|name",target,re.I):continue
            if not re.fullmatch(r"[A-Za-z][A-Za-z '-]{2,70}",query):continue
            if len(query.split())>8:continue
            text,slots=instantiate("Use the site's search facility to look for {QUERY}.",{"QUERY":query})
            row={"entity_group":"topic:"+query.casefold(),"id":"r1_m_"+a["action_id"],"text":text,"intent":"SEARCH","slots":slots,"source":"Mind2Web_search_action_adaptation",
                "review_status":"pending_review","label_tier":"silver","group_id":"mind2web_search_adaptation","template_id":"mind2web_search_adaptation","split":"train",
                "provenance":{"task_id":task["task_id"],"action_id":a["action_id"],"source_revision":task["source_revision"],
                    "license":"CC-BY-4.0","attribution":"Deng et al., Mind2Web, https://huggingface.co/datasets/osunlp/Mind2Web",
                    "mapping":"Observed TYPE into search-labelled control, conservative content/PII filter; silver adaptation"}}
            result.append({**row,"structured_goal":atomic_goal(row)})
    return result

def skeleton(row):
    if "_skeleton" in row:return re.sub(r"\s+"," ",re.sub(r"[^a-z{}_ ]","",row["_skeleton"].casefold())).strip()
    return template_skeleton(row)

def validate_goals(rows):
    import jsonschema
    validator=jsonschema.Draft202012Validator(GOAL_SCHEMA)
    for row in rows:
        g=row["structured_goal"];validator.validate(g)
        names=[a["action"] for a in g["ordered_actions"]]
        if "download" in names:
            if not g["required_confirmations"] or "request_approval" not in names or names.index("request_approval")>names.index("download"):raise ValueError("Unapproved download plan")
            if any(a["condition"]!="approved" for a in g["ordered_actions"] if a["action"]=="download"):raise ValueError("Download condition")
        if g["task_type"] in ["unsupported","clarification"] and len(names)!=1:raise ValueError("Unsupported request has executable actions")

def build(target):
    import difflib
    if target.exists():raise FileExistsError("Preserve existing dataset; choose a new output")
    old=read_jsonl(ROOT/"data/processed/nlp/annotated_source.jsonl")
    original_hash=sha256(ROOT/"data/processed/nlp/annotated_source.jsonl")
    raw=candidates()+real_search_candidates();seen={canonical(r["text"]) for r in old};dedup=[]
    for row in raw:
        key=canonical(row["text"])
        if key not in seen:seen.add(key);dedup.append(row)
    fam=defaultdict(list)
    for row in dedup:fam[row["group_id"]].append(row)
    keys=sorted(fam);sk={k:skeleton(fam[k][0]) for k in keys};parent={k:k for k in keys}
    def find(k):
        while parent[k]!=k:parent[k]=parent[parent[k]];k=parent[k]
        return k
    for i,a in enumerate(keys):
        for b in keys[i+1:]:
            if ("intent" in fam[a][0])!=("intent" in fam[b][0]):continue
            if "intent" in fam[a][0] and fam[a][0]["intent"]!=fam[b][0]["intent"]:continue
            if difflib.SequenceMatcher(None,sk[a],sk[b]).ratio()>=.90:parent[find(b)]=find(a)
    legacy=defaultdict(set)
    for row in old:legacy[template_skeleton(row)].add(row["split"])
    quarantine=[];retained=[]
    components=defaultdict(list)
    for k in keys:components[find(k)].append(k)
    eligible=defaultdict(list);forced={};excluded=set()
    for group,members in components.items():
        related=set()
        for k in members:
            if "intent" in fam[k][0]:
                for oldsk,splits in legacy.items():
                    if difflib.SequenceMatcher(None,sk[k],oldsk).ratio()>=.90:related|=splits
        if related&{"val","test"}:
            excluded.add(group)
            for k in members:quarantine.extend({**row,"quarantine_reason":"Near legacy held-out scaffold"} for row in fam[k])
            continue
        if "train" in related or "mind2web_search_adaptation" in members:forced[group]="train"
        else:eligible[fam[members[0]][0].get("intent","goal_"+fam[members[0]][0]["structured_goal"]["task_type"])].append(group)
    allocation=dict(forced);rng=random.Random(20261126)
    for category,groups in sorted(eligible.items()):
        groups=sorted(groups);rng.shuffle(groups)
        if len(groups)<3:
            for group in groups:allocation[group]="train"
            continue
        n=max(1,round(len(groups)*.15))
        for i,group in enumerate(groups):allocation[group]="test" if i<n else "val" if i<2*n else "train"
    def legacy_keys(r):
        slots={v["type"]:v["text"].casefold() for v in r["slots"]}
        result=set()
        if "QUERY" in slots:result.add("topic:"+slots["QUERY"])
        if "URL" in slots:result.add("url:"+slots["URL"])
        if "TARGET" in slots:result.add("target:"+slots["TARGET"])
        if "FILE_NAME" in slots:result.add("topic:"+re.sub(r"\\.[a-z0-9]+$","",slots["FILE_NAME"]).replace("_"," "))
        if "DIRECTION" in slots and "AMOUNT" in slots:result.add("scroll:"+slots["DIRECTION"]+":"+slots["AMOUNT"])
        return result
    legacy_train_entities=set().union(*(legacy_keys(r) for r in old if r["split"]=="train"))
    legacy_heldout_entities=set().union(*(legacy_keys(r) for r in old if r["split"] in ["val","test"]))
    forced_entities=legacy_train_entities|{r["entity_group"] for r in raw if r["source"]=="Mind2Web_search_action_adaptation"}
    entity_rejected=0
    # Both entity/task groups AND authored wording families are frozen before fitting.
    # Keep only the matching cells of this cross-product, avoiding paraphrases of an
    # identical query/URL/scroll task across generated splits.
    # Allocation is complete before any token vocabulary fitting or model execution.
    for group,members in components.items():
        if group in excluded:continue
        for k in members:
            for row in fam[k]:
                split=allocation[group]
                if row["entity_group"] in legacy_heldout_entities:
                    entity_rejected+=1
                    continue
                ev=int(hashlib.sha256((VERSION+row["entity_group"]).encode()).hexdigest()[:8],16)%100
                entity_split="train" if ev<74 or row["entity_group"] in forced_entities else "val" if ev<87 else "test"
                if row["source"]=="Mind2Web_search_action_adaptation":entity_split="train"
                if entity_split!=split:
                    entity_rejected+=1
                    continue
                row=copy.deepcopy(row);row.pop("_skeleton",None)
                row.update(split=split,group_id=group);retained.append(row)
    validate_goals(retained)
    atomic=[r for r in retained if "intent" in r]
    legacy_rows=[{**r,"label_tier":"silver","structured_goal":atomic_goal(r)} for r in old if r["split"] in ["train","val"]]
    atomic+=legacy_rows
    # Vocabulary and IDs fitted exclusively on training text, preserving original label names/IDs.
    prepared=[]
    for row in atomic:prepared.append({**row,**bio(row)})
    vocab={"<PAD>":0,"<UNK>":1}
    for token in sorted({t.casefold() for r in prepared if r["split"]=="train" for t in r["tokens"]}):vocab[token]=len(vocab)
    im={n:i for i,n in enumerate(INTENTS)};tm={n:i for i,n in enumerate(["O"]+[p+"-"+s for s in SLOTS for p in ["B","I"]])}
    for r in prepared:r.update(token_ids=[vocab.get(t.casefold(),1) for t in r["tokens"]],intent_id=im[r["intent"]],slot_ids=[tm[t] for t in r["bio_tags"]])
    all_rows=retained+legacy_rows
    for split in ["train","val","test"]:
        write_jsonl(target/"nlp"/(split+".jsonl"),[r for r in prepared if r["split"]==split])
        qwen=[]
        for row in all_rows:
            if row["split"]!=split:continue
            qwen.append({k:row[k] for k in ["id","text","group_id","split","source","label_tier","structured_goal","provenance"] if k in row})
        write_jsonl(target/"goals"/(split+".jsonl"),qwen)
    for name,mapping in [("vocabulary",vocab),("intent_to_id",im),("slot_to_id",tm)]:write_json(target/"nlp"/(name+".json"),mapping)
    write_json(target/"goal.schema.json",GOAL_SCHEMA)
    write_jsonl(target/"quarantined.jsonl",quarantine)
    file_hashes={p.relative_to(target).as_posix():sha256(p) for p in target.rglob("*") if p.is_file()}
    stats={"version":VERSION,"created_by":"AI generator, not a human reviewer","label_tier":"silver","human_approved":0,
        "entity_partition_rejected":entity_rejected,"generation_candidates":len(raw),"exact_duplicates_removed":len(raw)-len(dedup),"quarantined":len(quarantine),
        "instructions":len(all_rows),"new_instructions":len(retained),"compatible_atomic":len(prepared),
        "compound_instructions":sum("intent" not in r for r in retained),
        "generated_entity_overlap":0,
        "nlp_splits":dict(Counter(r["split"] for r in prepared)),"goal_splits":dict(Counter(r["split"] for r in all_rows)),
        "nlp_split_intents":{s:dict(Counter(r["intent"] for r in prepared if r["split"]==s)) for s in ["train","val","test"]},
        "sources":dict(Counter(r["source"] for r in all_rows)),"vocabulary_size":len(vocab),
        "max_atomic_tokens":max(len(r["tokens"]) for r in prepared),
        "family_assignments":{r["group_id"]:r["split"] for r in all_rows},
        "dedup_threshold":.90,"heldout_status":"Template/family-disjoint generated SILVER diagnostic; not independent human gold; no production test gate relaxed",
        "legacy_source_sha256":original_hash,"legacy_test_preserved_not_exported":sum(r["split"]=="test" for r in old),
        "file_hashes":file_hashes,"quality":{"schema_and_BIO":"passed","exact_duplicate_text":0,"group_overlap":0}}
    # Fail rather than assume or adjust splits to create coverage.
    for split in ["train","val","test"]:
        if set(stats["nlp_split_intents"].get(split,{}))!=set(INTENTS):raise ValueError("Missing class in "+split)
    groups=defaultdict(set)
    for r in all_rows:groups[r["group_id"]].add(r["split"])
    if any(len(s)>1 for s in groups.values()):raise ValueError("Family leakage")
    if len({canonical(r["text"]) for r in all_rows})!=len(all_rows):raise ValueError("Duplicate instruction")
    entity_splits=defaultdict(set)
    for row in retained:entity_splits[row["entity_group"]].add(row["split"])
    if any(len(v)>1 for v in entity_splits.values()):raise ValueError("Generated task/entity leakage")
    write_json(target/"manifest.json",stats)
    print(json.dumps({k:v for k,v in stats.items() if k not in ["family_assignments","file_hashes"]}))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);a=p.parse_args();build(a.output.resolve())
