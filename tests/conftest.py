import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import pytest

@pytest.fixture
def command():
    return {'id':'fixture1','text':'Search for solar papers','intent':'SEARCH',
            'slots':[{'type':'QUERY','start':11,'end':23,'text':'solar papers'}],
            'source':'test_fixture','review_status':'pending_review','group_id':'search1','split':None}
