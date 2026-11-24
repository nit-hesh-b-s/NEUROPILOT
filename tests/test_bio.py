import pytest
from prepare_nlp import bio

def test_bio(command):
    assert bio(command)=={'tokens':['Search','for','solar','papers'],
                         'token_offsets':[[0,6],[7,10],[11,16],[17,23]],
                         'bio_tags':['O','O','B-QUERY','I-QUERY']}

def test_character_alignment(command):
    for token,(start,end) in zip(bio(command)['tokens'],bio(command)['token_offsets']):
        assert command['text'][start:end]==token

def test_reject_offset_mismatch(command):
    command['slots'][0]['start']=12
    with pytest.raises(ValueError):bio(command)

def test_reject_overlap(command):
    command['slots'].append({'type':'TARGET','start':17,'end':23,'text':'papers'})
    with pytest.raises(ValueError):bio(command)

def test_reject_partial_token(command):
    command['slots']=[{'type':'QUERY','start':12,'end':16,'text':'olar'}]
    with pytest.raises(ValueError):bio(command)

def test_punctuation_unicode(command):
    command['text']='Search café-net.';command['slots']=[{'type':'QUERY','start':7,'end':15,'text':'café-net'}]
    assert bio(command)['bio_tags']==['O','B-QUERY','I-QUERY','I-QUERY','O']

def test_astral_unicode_offsets_are_codepoints(command):
    command['text']='🔎 Search for solar papers'
    command['slots']=[{'type':'QUERY','start':13,'end':25,'text':'solar papers'}]
    result=bio(command)
    assert result['token_offsets']==[[0,1],[2,8],[9,12],[13,18],[19,25]]
    assert result['bio_tags']==['O','O','O','B-QUERY','I-QUERY']
