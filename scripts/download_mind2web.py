"""Acquire compressed official train shards, inspect a sample, then optionally expand."""
import argparse
from collections import Counter
import pyarrow.parquet as pq
from common import ROOT, read_json, read_jsonl, write_json, write_jsonl, download

def convert_task(row, revision, source_file, split='train'):
    required = ['annotation_id','website','domain','subdomain','confirmed_task','actions','action_reprs']
    if any(k not in row for k in required): raise ValueError('Missing Mind2Web fields')
    if not row['annotation_id'] or not row['confirmed_task'].strip(): raise ValueError('Empty task')
    if len(row['actions']) != len(row['action_reprs']): raise ValueError('Action representation alignment')
    actions = []
    for index, action in enumerate(row['actions']):
        operation = action['operation']
        actions.append({'action_id':action['action_uid'],'index':index,
                        'operation':operation['op'].upper(), 'original_operation':operation.get('original_op'),
                        'value':operation.get('value',''), 'target_description':row['action_reprs'][index],
                        'target_candidates':action.get('pos_candidates',[]),
                        'source_dataset':'Mind2Web','task_id':row['annotation_id'],'source_split':split,
                        'source_revision':revision, 'source_file':source_file})
    return {'source_dataset':'Mind2Web','task_id':row['annotation_id'],'website':row['website'],
            'domain':row['domain'],'subdomain':row['subdomain'],'task':row['confirmed_task'],
            'source_split':split,'source_revision':revision,'source_file':source_file,'actions':actions}

def preprocess():
    folder = ROOT/'data/interim/download_manifests/source_snapshots/Mind2Web'
    revision = read_json(folder/'info.json')['sha']
    conversion = read_json(folder/'conversion.json')['sha']
    tasks, invalid, seen = [], [], set()
    for path in sorted((ROOT/'data/raw/mind2web').glob('*')):
        if path.suffix == '.parquet':
            # Nested action metadata only; HTML remains untouched in the raw shard.
            columns = ['website','domain','subdomain','annotation_id','confirmed_task','action_reprs',
                       'actions.list.element.action_uid','actions.list.element.operation',
                       'actions.list.element.pos_candidates']
            rows = pq.ParquetFile(path).read(columns=columns).to_pylist()
            file_revision = conversion
        elif path.suffix == '.json': rows = read_json(path); file_revision = revision
        else: continue
        for row in rows:
            if row.get('annotation_id') in seen: continue
            try:
                task = convert_task(row,file_revision,path.name)
                tasks.append(task); seen.add(task['task_id'])
            except (KeyError,ValueError,TypeError) as exc:
                invalid.append({'source_file':path.name,'task_id':row.get('annotation_id'),'error':str(exc)})
    output = ROOT/'data/processed/mind2web'
    write_jsonl(output/'tasks.jsonl',tasks)
    write_jsonl(output/'actions.jsonl',(a for t in tasks for a in t['actions']))
    write_jsonl(output/'mapping_candidates.jsonl',({'task_id':t['task_id'],'task':t['task'],
        'proposed_intent':None,'review_status':'needs_review','reason':'Complex task: no verified intent/BIO mapping',
        'source_dataset':'Mind2Web','source_split':t['source_split']} for t in tasks))
    operations = Counter(a['operation'] for t in tasks for a in t['actions'])
    stats = {'tasks':len(tasks),'actions':sum(operations.values()),'operations':dict(operations),
             'unsupported_operations':{k:v for k,v in operations.items() if k not in ['CLICK','TYPE','SELECT']},
             'invalid_records':invalid,'original_revision':revision,'conversion_revision':conversion,
             'source_splits':dict(Counter(t['source_split'] for t in tasks)),
             'websites':len({t['website'] for t in tasks})}
    write_json(ROOT/'reports/statistics/mind2web.json',stats)
    print(stats)
    return stats

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--expand',action='store_true')
    parser.add_argument('--preprocess-only',action='store_true'); args = parser.parse_args()
    if args.preprocess_only: preprocess(); return
    folder = ROOT/'data/interim/download_manifests/source_snapshots/Mind2Web'
    metadata = read_json(folder/'parquet.json')
    revision = read_json(folder/'conversion.json')['sha']
    checksums={r['path']:r.get('lfs',{}).get('oid') for r in read_json(folder/'conversion-tree.json')}
    shards = metadata['parquet_files'] if args.expand else metadata['parquet_files'][:1]
    for shard in shards:
        url = shard['url'].replace('refs%2Fconvert%2Fparquet',revision)
        remote_path=url.split(f'/{revision}/',1)[1]
        download(url,ROOT/'data/raw/mind2web'/shard['filename'],expected_sha256=checksums.get(remote_path))
        # Validate first real shard before expanding.
        if shard == shards[0]: preprocess()
    preprocess()

if __name__ == '__main__': main()
