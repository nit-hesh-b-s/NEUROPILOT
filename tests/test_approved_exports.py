from pathlib import Path
from PIL import Image
import export_approved_datasets as exporter
from common import read_jsonl
from review_support import fingerprint
from review_commands import apply_command_decisions
from review_annotations import apply_decisions

def test_provisional_fixture_data_never_enters_approved_export(tmp_path,monkeypatch,command):
    monkeypatch.setattr(exporter,'ROOT',tmp_path)
    row={'id':'synthetic','split':'train','review_status':'needs_review','source_type':'local_fixture',
        'annotations':[{'class_id':1,'bbox_xyxy':[10,10,20,20],'reliability_status':'fixture_verified'}]}
    command['split']='test'
    result=exporter.export_approved([command],[row],tmp_path/'data/processed/training_ready')
    assert result['nlp']['human_approved']==result['vision']['human_approved_images']==0
    assert result['nlp']['decision']==result['vision']['decision']=='NOT READY'
    assert not list((tmp_path/'data/processed/training_ready/vision/images').rglob('*.png'))

def test_only_named_recorded_approvals_exported(tmp_path,monkeypatch,command):
    monkeypatch.setattr(exporter,'ROOT',tmp_path)
    command.update(split='train')
    command=apply_command_decisions([command],[{'id':command['id'],'reviewer':'SYNTHETIC TEST FIXTURE','decision':'reviewed','record_sha256':fingerprint(command)}],require_fingerprint=True)[0]
    image=tmp_path/'data/raw/synthetic.png';image.parent.mkdir(parents=True);Image.new('RGB',(100,100)).save(image)
    row={'id':'synthetic','split':'test','width':100,'height':100,'image_path':'data/raw/synthetic.png',
        'review_status':'needs_review','source_type':'local_fixture','group_id':'synthetic_test',
        'annotations':[{'class_id':2,'bbox_xyxy':[10,10,20,20]}]}
    row=apply_decisions([row],[{'id':row['id'],'reviewer':'SYNTHETIC TEST FIXTURE','decision':'reviewed','record_sha256':fingerprint(row)}],require_fingerprint=True)[0]
    target=tmp_path/'data/processed/training_ready';result=exporter.export_approved([command],[row],target)
    assert result['nlp']['human_approved']==result['vision']['human_approved_boxes']==1
    assert read_jsonl(target/'nlp/train.jsonl')[0]['split']=='train'
    assert (target/'vision/labels/test/synthetic.txt').read_text().startswith('2 0.15000000')
    assert result['nlp']['decision']==result['vision']['decision']=='NOT READY'
