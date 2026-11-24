"""Adversarial gate checks use deterministic synthetic fixtures, never real approvals."""
import copy
import random
import pytest
from PIL import Image
import export_approved_datasets as exporter
from common import INTENTS,read_json,write_json
from create_command_dataset import fill
from review_support import fingerprint,recorded_approval
from review_commands import apply_command_decisions
from review_annotations import apply_decisions

@pytest.fixture
def complete_source(tmp_path,monkeypatch):
    monkeypatch.setattr(exporter,'ROOT',tmp_path)
    templates={'OPEN_WEBSITE':('Open {WEBSITE}.',{'WEBSITE':'Example'}),
        'SEARCH':('Search for {QUERY}.',{'QUERY':'topic'}),'FIND_DOCUMENT':('Find the document {FILE_NAME}.',{'FILE_NAME':'Manual'}),
        'DOWNLOAD_FILE':('Download {TARGET}.',{'TARGET':'selected file'}),'NAVIGATE_BACK':('Go back.',{}),
        'SCROLL':('Scroll {DIRECTION} {AMOUNT}.',{'DIRECTION':'down','AMOUNT':'200 pixels'}),'OUT_OF_SCOPE':('Write a poem.',{})}
    commands=[]
    for i,intent in enumerate(INTENTS):
        text,slots=fill(*templates[intent]);commands.append({'id':f'synthetic_{i}','text':text,'intent':intent,'slots':slots,'source':'independent_test_fixture',
            'group_id':f'synthetic_train_{i}','split':'train','review_status':'pending_review'})
    for split in ['val','test']:
        text,slots=fill('Search for {QUERY}.',{'QUERY':split+' topic'})
        commands.append({'id':'synthetic_'+split,'text':text,'intent':'SEARCH','slots':slots,'source':'independent_test_fixture',
            'group_id':'synthetic_'+split,'split':split,'review_status':'pending_review'})
    decisions=[{'id':r['id'],'dataset':'nlp','reviewer':'SYNTHETIC UNIT FIXTURE','decision':'reviewed','record_sha256':fingerprint(r)} for r in commands]
    commands=apply_command_decisions(commands,decisions,require_fingerprint=True)
    images=[]
    for i,split in enumerate(['train','val','test']):
        path=tmp_path/f'data/raw/{split}.png';path.parent.mkdir(parents=True,exist_ok=True)
        rng=random.Random(600+i);image=Image.new('RGB',(100,100));image.putdata([(rng.randrange(256),rng.randrange(256),rng.randrange(256)) for _ in range(10000)]);image.save(path)
        row={'id':'synthetic_image_'+split,'split':split,'width':100,'height':100,'image_path':f'data/raw/{split}.png','source_type':'local_fixture',
            'group_id':'synthetic_image_'+split,'review_status':'needs_review','annotations':[{'class_id':c,'bbox_xyxy':[c*12+1,5,c*12+9,15]} for c in range(6)]}
        decision={'id':row['id'],'dataset':'vision','reviewer':'SYNTHETIC UNIT FIXTURE','decision':'reviewed','record_sha256':fingerprint(row)}
        images.append(apply_decisions([row],[decision],require_fingerprint=True)[0])
    return commands,images,tmp_path/'data/processed/training_ready'

def test_complete_independent_synthetic_contract_can_pass(complete_source):
    commands,images,target=complete_source;result=exporter.export_approved(commands,images,target)
    assert result['nlp']['decision']==result['vision']['decision']=='READY'
    assert result['format_version']==2 and result['exported_at'] and result['dataset_version']
    assert result['exported_file_hashes'] and not result['artifact_validation_errors']

def test_cached_ready_flags_do_not_override_source_reviews(complete_source):
    commands,images,target=complete_source
    commands[0]['review_status']='pending_review'
    result=exporter.export_approved(commands,images,target);assert result['nlp']['decision']=='NOT READY'
    marker=read_json(target/'approval_manifest.json');marker['nlp']['decision']='READY';marker['nlp']['blockers']=[];write_json(target/'approval_manifest.json',marker)
    assert exporter.export_approved(commands,images,target)['nlp']['decision']=='NOT READY'

def test_export_tampering_is_detected_without_overwriting(complete_source):
    commands,images,target=complete_source;exporter.export_approved(commands,images,target)
    label=target/'vision/labels/test/synthetic_image_test.txt';label.write_text('99 .5 .5 .2 .2\n')
    result=exporter.export_approved(commands,images,target)
    assert result['vision']['decision']=='NOT READY' and result['artifact_validation_errors']
    assert label.read_text().startswith('99')

def test_annotation_edits_invalidate_old_approval(complete_source):
    commands,images,target=complete_source
    commands[0]['text']='Different command';commands[0]['slots']=[]
    images[0]['annotations'][0]['class_id']=1
    assert not recorded_approval(commands[0]) and not recorded_approval(images[0])
    result=exporter.export_approved(commands,images,target)
    assert result['nlp']['decision']==result['vision']['decision']=='NOT READY'

def test_cross_split_group_leakage_fails_gate(complete_source):
    commands,images,target=complete_source
    commands[-1]['group_id']=commands[0]['group_id']
    images[-1]['group_id']=images[0]['group_id']
    result=exporter.export_approved(commands,images,target)
    assert result['nlp']['decision']==result['vision']['decision']=='NOT READY'
    assert result['source_integrity_errors']['nlp'] and result['source_integrity_errors']['vision']

def test_zero_approvals_create_manifest_only(complete_source):
    commands,images,target=complete_source
    for row in commands+images:row['review_status']='pending_review';row.pop('review_history')
    result=exporter.export_approved(commands,images,target)
    assert result['export_status']=='NO_APPROVED_RECORDS'
    assert list(target.rglob('*'))==[target/'approval_manifest.json']

def test_missing_fingerprints_rejected_by_production_import_path(complete_source):
    commands,images,_=complete_source
    with pytest.raises(ValueError,match='fingerprint'):
        apply_command_decisions(commands,[{'id':commands[0]['id'],'reviewer':'SYNTHETIC UNIT FIXTURE','decision':'rejected'}],require_fingerprint=True)
    with pytest.raises(ValueError,match='fingerprint'):
        apply_decisions(images,[{'id':images[0]['id'],'reviewer':'SYNTHETIC UNIT FIXTURE','decision':'rejected'}],require_fingerprint=True)

def test_vocabulary_is_training_only(complete_source):
    commands,images,target=complete_source;exporter.export_approved(commands,images,target)
    vocabulary=read_json(target/'nlp/vocabulary.json')
    assert 'val' not in vocabulary and 'test' not in vocabulary
    assert vocabulary['<PAD>']==0 and vocabulary['<UNK>']==1
