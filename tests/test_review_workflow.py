import copy
import pytest
from review_support import fingerprint,preserve_splits
from review_annotations import apply_decisions
from review_commands import apply_command_decisions
from review_webui import apply_webui_decisions
from audit_dataset_quality import quarantine_reason,recorded_approval

def test_frozen_splits_survive_label_corrections_and_rejections(command):
    frozen={'fixture1':{'split':'test','group_id':'original_group'}}
    result=preserve_splits([{**command,'intent':'FIND_DOCUMENT'}],frozen)[0]
    assert result['split']=='test' and result['group_id']=='original_group'

def test_command_review_does_not_change_source_or_split(command):
    command.update(split='test')
    decision={'id':command['id'],'dataset':'nlp','reviewer':'SYNTHETIC TEST REVIEWER','decision':'reviewed','record_sha256':fingerprint(command)}
    result=apply_command_decisions([command],[decision])[0]
    assert result['split']=='test' and result['group_id']==command['group_id']
    assert command['review_status']=='pending_review' and recorded_approval(result)
    assert apply_command_decisions([result],[decision])==[result]

def test_stale_command_review_rejected(command):
    with pytest.raises(ValueError,match='Stale'):
        apply_command_decisions([command],[{'id':command['id'],'dataset':'nlp','reviewer':'TEST','decision':'reviewed','record_sha256':'old'}])

def test_rejection_does_not_require_repairing_invalid_spans(command):
    command['slots'][0]['end']=999
    assert apply_command_decisions([command],[{'id':command['id'],'reviewer':'TEST','decision':'rejected'}])[0]['review_status']=='rejected'

def test_visual_decision_inputs_and_history_immutable():
    row={'id':'synthetic','width':100,'height':100,'review_status':'needs_review','split':'val','annotations':[{'class_id':1,'bbox_xyxy':[1,1,10,10]}]}
    decision={'id':'synthetic','dataset':'vision','reviewer':'SYNTHETIC TEST REVIEWER','decision':'reviewed','record_sha256':fingerprint(row),'annotations':[{'class_id':2,'bbox_xyxy':[2,2,20,20]}]}
    before=copy.deepcopy(decision);result=apply_decisions([row],[decision])[0]
    assert decision==before and row['annotations'][0]['class_id']==1
    assert result['split']=='val' and result['review_history'][0]['previous_annotations']==row['annotations']
    assert apply_decisions([result],[decision])==[result]

def test_visual_stale_decisions_and_invalid_acceptance_rejected():
    row={'id':'synthetic','width':100,'height':100,'review_status':'needs_review','annotations':[{'class_id':1,'bbox_xyxy':[-1,1,10,10]}]}
    decision={'id':'synthetic','reviewer':'TEST','decision':'reviewed','record_sha256':'old'}
    with pytest.raises(ValueError,match='Stale'):apply_decisions([row],[decision])
    decision.pop('record_sha256')
    with pytest.raises(ValueError):apply_decisions([row],[decision])
    decision['decision']='rejected';assert apply_decisions([row],[decision])[0]['review_status']=='rejected'

def test_webui_reviews_are_separate_and_recompute_yolo():
    row={'id':'synthetic_webui','width':100,'height':100,'review_status':'needs_review','source_split':'train','annotations':[]}
    decision={'id':row['id'],'dataset':'webui','reviewer':'TEST','decision':'reviewed','record_sha256':fingerprint(row),'annotations':[{'class_id':2,'bbox_xyxy':[10,10,20,20]}]}
    result=apply_webui_decisions([row],[decision])[0]
    assert result['annotations'][0]['yolo']==[.15,.15,.1,.1]
    assert row['annotations']==[] and result['source_split']=='train'
    with pytest.raises(ValueError):apply_decisions([row],[decision])

@pytest.mark.parametrize('box,expected',[([0,900,100,950],'fully_offscreen'),([0,0,0,5],'nonpositive_area'),([-1,0,10,5],'partially_clipped'),([0,0,10,10],'ambiguous_role_mapping')])
def test_quarantine_reasons(box,expected):assert quarantine_reason({'original_box':box})==expected
