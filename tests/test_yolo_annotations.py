import pytest
from download_webui import to_yolo
from prepare_yolo import approved
from review_annotations import apply_decisions
from validate_datasets import validate_image_label
from PIL import Image
import prepare_yolo
from common import write_jsonl

def test_yolo_conversion():assert to_yolo([10,20,30,60],100,100)==[.2,.4,.2,.4]

@pytest.mark.parametrize('box',[[0,0,0,1],[-1,0,10,10],[1,1,101,10],[5,5,1,1],[0,0,float('nan'),10]])
def test_limits(box):
    with pytest.raises(ValueError):to_yolo(box,100,100)

def test_gold_test_gate():
    row={'review_status':'needs_review','source_type':'local_fixture','split':'test','annotations':[{'reliability_status':'fixture_verified'}]}
    assert not approved(row)
    row['split']='val';assert not approved(row)
    row['split']='train';assert approved(row)
    row['review_status']='rejected';assert not approved(row)

def test_review_history():
    row={'id':'synthetic','width':100,'height':100,'review_status':'needs_review','annotations':[]}
    result=apply_decisions([row],[{'id':'synthetic','reviewer':'Unit Test Fixture','decision':'reviewed',
        'annotations':[{'class_id':1,'bbox_xyxy':[10,10,20,20]}]}])[0]
    assert result['review_status']=='reviewed' and len(result['review_history'])==1
    assert row['review_status']=='needs_review'

def test_image_label_matching(tmp_path):
    image=tmp_path/'test.png';Image.new('RGB',(100,100)).save(image)
    label=tmp_path/'test.txt'
    assert validate_image_label(image,label)==['Missing label file']
    label.write_text('1 .5 .5 .2 .2\n');assert validate_image_label(image,label)==[]
    label.write_text('1 .1 .1 .8 .8\n');assert validate_image_label(image,label)

def test_rejected_images_removed_from_canonical_export_but_preserved(tmp_path,monkeypatch):
    monkeypatch.setattr(prepare_yolo,'ROOT',tmp_path)
    image=tmp_path/'data/raw/custom_screenshots/synthetic.png';image.parent.mkdir(parents=True)
    Image.new('RGB',(100,100)).save(image)
    row={'id':'synthetic','split':'train','width':100,'height':100,'source_type':'local_fixture',
         'image_path':'data/raw/custom_screenshots/synthetic.png','review_status':'needs_review',
         'annotations':[{'class_id':1,'bbox_xyxy':[10,10,20,20],'reliability_status':'fixture_verified'}]}
    proposals=tmp_path/'data/interim/annotation_review/proposals.jsonl';write_jsonl(proposals,[row])
    prepare_yolo.main();prepare_yolo.main()
    assert len(list((tmp_path/'data/processed/vision/images/train').glob('*.png')))==1
    row['review_status']='rejected';write_jsonl(proposals,[row]);prepare_yolo.main()
    assert not list((tmp_path/'data/processed/vision/images/train').glob('*.png'))
    assert len(list((tmp_path/'data/interim/yolo_exports').rglob('synthetic.txt')))==1
    assert image.exists()
