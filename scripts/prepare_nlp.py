"""Deterministic offset-preserving BIO and grouped stratified split preparation."""
import random
import re
import difflib
import jsonschema
from collections import Counter,defaultdict
from common import ROOT, INTENTS, SLOTS, SEED, read_jsonl, read_json, write_jsonl, write_json, canonical
TOKEN_PATTERN = re.compile(r'\w+|[^\w\s]', re.UNICODE)
COMMAND_SCHEMA=jsonschema.Draft202012Validator(read_json(ROOT/'configs/command.schema.json'))

def validate_command(row):
    try:COMMAND_SCHEMA.validate(row)
    except jsonschema.ValidationError as exc:raise ValueError(f'Malformed annotation: {exc.message}') from exc
    required=['id','text','intent','slots','source','review_status','group_id','split']
    if any(key not in row for key in required): raise ValueError('Missing annotation field')
    if not isinstance(row['text'],str) or not row['text'].strip(): raise ValueError('Empty command')
    if row['intent'] not in INTENTS: raise ValueError('Invalid intent')
    if row['review_status'] not in ['pending_review','reviewed','rejected']: raise ValueError('Invalid review state')
    if not row['group_id'] or not row['id']: raise ValueError('Missing identity')
    if row['split'] not in [None,'train','val','test']: raise ValueError('Invalid split')
    previous=0
    for slot in sorted(row['slots'],key=lambda x:x['start']):
        if slot['type'] not in SLOTS: raise ValueError('Invalid slot')
        start,end=slot['start'],slot['end']
        if type(start) is not int or type(end) is not int or not 0<=start<end<=len(row['text']): raise ValueError('Invalid span')
        if start<previous: raise ValueError('Overlapping slots')
        if row['text'][start:end]!=slot['text']: raise ValueError('Offset/text mismatch')
        previous=end
    if row['intent']=='OUT_OF_SCOPE' and row['slots']: raise ValueError('Unsupported command has slots')

def bio(row):
    validate_command(row)
    tokens=list(TOKEN_PATTERN.finditer(row['text'])); tags=['O']*len(tokens)
    for slot in row['slots']:
        indices=[i for i,t in enumerate(tokens) if t.start()>=slot['start'] and t.end()<=slot['end']]
        if not indices or tokens[indices[0]].start()!=slot['start'] or tokens[indices[-1]].end()!=slot['end']:
            raise ValueError('Slot boundary splits a token or includes whitespace')
        for index,i in enumerate(indices): tags[i]=('B-' if index==0 else 'I-')+slot['type']
    return {'tokens':[t.group() for t in tokens],'token_offsets':[[t.start(),t.end()] for t in tokens],'bio_tags':tags}

def split_grouped(rows,seed=SEED):
    groups=defaultdict(list)
    for row in rows: groups[row['group_id']].append(row)
    by_intent=defaultdict(list)
    for group,records in groups.items():
        if len({r['intent'] for r in records})!=1: raise ValueError('Mixed-intent group')
        by_intent[records[0]['intent']].append(group)
    assignment={}; rng=random.Random(seed)
    for intent in sorted(by_intent):
        names=sorted(by_intent[intent]); rng.shuffle(names)
        total=sum(len(groups[g]) for g in names)
        # Subset-sum gives the closest achievable record proportions without breaking groups.
        remaining=names[:]
        for split,ratio in [('train',.70),('val',.15)]:
            options={0:[]}
            for name in remaining:
                for size,chosen in list(options.items()):
                    options.setdefault(size+len(groups[name]),chosen+[name])
            target=round(total*ratio)
            best=min(options,key=lambda n:(abs(n-target),n>target))
            chosen=options[best]
            for group in chosen: assignment[group]=split
            remaining=[g for g in remaining if g not in chosen]
        for group in remaining: assignment[group]='test'
    result=[{**r,'split':assignment[r['group_id']]} for r in rows]
    seen={}
    for row in result:
        key=canonical(row['text'])
        if key in seen: raise ValueError(f'Duplicate command {row["id"]} / {seen[key]}')
        seen[key]=row['id']
    return result

def template_skeleton(row):
    text=row['text']
    for slot in sorted(row['slots'],key=lambda s:s['start'],reverse=True):
        text=text[:slot['start']]+'{'+slot['type']+'}'+text[slot['end']:]
    text=re.sub(r'[^a-z{}_ ]','',text.casefold())
    return re.sub(r'^(please |plase |could you |can you |kindly |now |for me |when ready |next |if possible )+','',text)

def cluster_similar_groups(rows,threshold=.92):
    """Conservatively join highly similar slot-masked constructions before splitting."""
    skeletons=defaultdict(set);intents={}
    for row in rows:
        skeletons[row['group_id']].add(template_skeleton(row));intents[row['group_id']]=row['intent']
    parent={g:g for g in skeletons}
    def find(g):
        while parent[g]!=g: g=parent[g]
        return g
    names=sorted(skeletons)
    for index,group in enumerate(names):
        for other in names[index+1:]:
            if intents[group]!=intents[other]: continue
            if max(difflib.SequenceMatcher(None,a,b).ratio() for a in skeletons[group] for b in skeletons[other])>=threshold:
                left,right=find(group),find(other)
                parent[max(left,right)]=min(left,right)
    return [{**r,'authored_group_id':r.get('authored_group_id',r['group_id']),'group_id':find(r['group_id'])} for r in rows]

def main():
    source=ROOT/'data/interim/annotation_review/commands_reviewed.jsonl'
    if not source.exists(): source=ROOT/'data/raw/custom_commands/commands.jsonl'
    rows=read_jsonl(source)
    if not rows: raise ValueError('Source command dataset is empty')
    if len({r['id'] for r in rows})!=len(rows): raise ValueError('Duplicate IDs')
    frozen_source=ROOT/'data/processed/nlp/annotated_source.jsonl'
    baseline=ROOT/'data/interim/qa_baseline/baseline.json'
    if frozen_source.exists() or baseline.exists():
        from review_support import preserve_splits
        frozen={r['id']:{'split':r['split'],'group_id':r['group_id']} for r in read_jsonl(frozen_source)}
        if baseline.exists():frozen=read_json(baseline)['command_splits']
        rows=preserve_splits(rows,frozen)
        rows=[r for r in rows if r['review_status']!='rejected']
        if len({canonical(r['text']) for r in rows})!=len(rows):raise ValueError('Reviewed corrections introduce duplicate commands')
    else:rows=split_grouped(cluster_similar_groups([r for r in rows if r['review_status']!='rejected']))
    prepared=[{**r,**bio(r)} for r in rows]
    target=ROOT/'data/processed/nlp'
    # Full source annotations retain generation provenance and the definitive split.
    write_jsonl(target/'annotated_source.jsonl',rows)
    for split in ['train','val','test']: write_jsonl(target/f'{split}.jsonl',[r for r in prepared if r['split']==split])
    intent_map={v:i for i,v in enumerate(INTENTS)}
    tags=['O']+[f'{prefix}-{slot}' for slot in SLOTS for prefix in ['B','I']]
    slot_map={v:i for i,v in enumerate(tags)}
    for name,mapping in [('intent',intent_map),('slot',slot_map)]:
        write_json(target/f'{name}_to_id.json',mapping); write_json(target/f'id_to_{name}.json',{v:k for k,v in mapping.items()})
    # Casefolded word/punctuation vocabulary is fitted ONLY on training tokens.
    vocabulary={'<PAD>':0,'<UNK>':1}
    for token in sorted({t.casefold() for r in prepared if r['split']=='train' for t in r['tokens']}):
        vocabulary[token]=len(vocabulary)
    write_json(target/'vocabulary.json',vocabulary)
    for split in ['train','val','test']:
        subset=[{**r,'token_ids':[vocabulary.get(t.casefold(),1) for t in r['tokens']],
                 'intent_id':intent_map[r['intent']],'slot_ids':[slot_map[t] for t in r['bio_tags']]} for r in prepared if r['split']==split]
        write_jsonl(target/f'{split}.jsonl',subset)
    stats={'total':len(rows),'intents':dict(Counter(r['intent'] for r in rows)),
           'slots':dict(Counter(s['type'] for r in rows for s in r['slots'])),
           'bio_labels':dict(Counter(t for r in prepared for t in r['bio_tags'])),
           'sources':dict(Counter(r['source'] for r in rows)),
           'review_status':dict(Counter(r['review_status'] for r in rows)),
           'splits':dict(Counter(r['split'] for r in rows)),
           'split_intents':{s:dict(Counter(r['intent'] for r in rows if r['split']==s)) for s in ['train','val','test']},
           'groups':len({r['group_id'] for r in rows}),'vocabulary_size':len(vocabulary),
           'average_tokens':sum(len(r['tokens']) for r in prepared)/len(rows),
           'max_tokens':max(len(r['tokens']) for r in prepared),
           'duplicates':0,'invalid_spans':0,'group_leakage':0,'seed':SEED}
    write_json(ROOT/'reports/statistics/nlp.json',stats); print(stats)

if __name__=='__main__': main()
