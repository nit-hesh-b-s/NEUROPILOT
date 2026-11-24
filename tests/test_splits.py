import pytest
from common import read_jsonl,ROOT
from prepare_nlp import split_grouped,cluster_similar_groups

def test_grouped_stratification(command):
    rows=[{**command,'id':f'{i}_{j}','group_id':f'g{i}','text':f'command {i} variation {j}'} for i in range(20) for j in range(4)]
    result=split_grouped(rows)
    groups={}
    for row in result:
        groups.setdefault(row['group_id'],set()).add(row['split'])
    assert all(len(v)==1 for v in groups.values())
    assert [sum(r['split']==s for r in result) for s in ['train','val','test']]==[56,12,12]
    assert result==split_grouped(rows)

def test_duplicates_rejected(command):
    with pytest.raises(ValueError):split_grouped([command,{**command,'id':'other'}])

def test_paraphrase_clustering(command):
    rows=[command,{**command,'id':'other','group_id':'search2'}]
    assert len({r['group_id'] for r in cluster_similar_groups(rows)})==1

def test_provenance_preserved(command):
    row=split_grouped([command])[0]
    assert row['source']==command['source'] and row['review_status']==command['review_status']
