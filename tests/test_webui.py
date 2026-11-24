import io
from PIL import Image
from download_webui import map_labels,convert_record
from download_webui import coordinate_scale
import pytest

def test_conservative_mapping():
    assert map_labels(['textbox']) is None
    assert map_labels(['StaticText','link'])==2
    assert map_labels(['searchbox'])==0
    assert map_labels(['button'])==1
    assert map_labels(['tab'])==3
    assert map_labels(['menuitem']) is None
    assert map_labels(['image']) is None

def test_conversion_geometry_and_provenance():
    stream=io.BytesIO();Image.new('RGB',(1200,800),'white').save(stream,format='PNG')
    row={'image':{'bytes':stream.getvalue()},'labels':[['link'],['textbox'],['button']],
         'borderBoxes':[[100,100,300,200],[50,50,100,80],[-1,0,10,10]],'key_name':'default_1280-720'}
    image,record,review=convert_record(row,'synthetic','pinned-revision')
    assert image.size==(1200,800) and len(record['annotations'])==1 and len(review)==2
    annotation=record['annotations'][0]
    assert annotation['source_revision']=='pinned-revision' and annotation['original_labels']==['link']
    assert annotation['review_status']=='needs_review' and record['source_page_id'] is None

def test_documented_profile_scale():
    assert coordinate_scale('default_1280-720')==1
    assert coordinate_scale('iPad-Pro')==2
    assert coordinate_scale('iPhone-13 Pro')==3
    with pytest.raises(ValueError):coordinate_scale('unknown')

def test_tablet_coordinates_scaled_before_normalization():
    stream=io.BytesIO();Image.new('RGB',(1200,800)).save(stream,format='PNG')
    row={'image':{'bytes':stream.getvalue()},'labels':[['button']],
         'borderBoxes':[[100,100,300,200]],'key_name':'iPad-Pro'}
    _,record,_=convert_record(row,'synthetic-tablet','revision')
    annotation=record['annotations'][0]
    assert annotation['original_box']==[100,100,300,200]
    assert annotation['bbox_xyxy']==[200,200,600,400] and annotation['coordinate_scale']==2
