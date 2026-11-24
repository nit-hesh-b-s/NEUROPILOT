import pytest
from download_mind2web import convert_task

def fixture_task():
    return {'annotation_id':'test-source-id','website':'fixture','domain':'test','subdomain':'test',
            'confirmed_task':'An independent synthetic conversion test','action_reprs':['[button] details -> CLICK','[textbox] -> TYPE: test'],
            'actions':[{'action_uid':'a1','operation':{'op':'CLICK','original_op':'HOVER','value':''},'pos_candidates':[]},
                       {'action_uid':'a2','operation':{'op':'TYPE','value':'test'},'pos_candidates':[{'tag':'input','backend_node_id':'1'}]}]}

def test_conversion_order_and_provenance():
    task=convert_task(fixture_task(),'revision','fixture.json','test_website')
    assert [a['action_id'] for a in task['actions']]==['a1','a2']
    assert task['source_split']=='test_website' and task['source_revision']=='revision'
    assert task['actions'][0]['original_operation']=='HOVER'
    assert task['actions'][1]['target_candidates'][0]['backend_node_id']=='1'
    assert 'bbox' not in task['actions'][0]

def test_unknown_operation_preserved():
    row=fixture_task();row['actions'][0]['operation']['op']='future_op'
    assert convert_task(row,'r','f')['actions'][0]['operation']=='FUTURE_OP'

def test_missing_malformed_record():
    row=fixture_task();del row['confirmed_task']
    with pytest.raises(ValueError):convert_task(row,'r','f')

def test_action_alignment():
    row=fixture_task();row['action_reprs'].pop()
    with pytest.raises(ValueError):convert_task(row,'r','f')
