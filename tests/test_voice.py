"""Voice validation and submission safety without training or network access."""
import io
import sys
import wave
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pytest
from neuropilot.agent.voice import decode_recording,SpeechRecognizer,SpeechError,submission_key
from neuropilot.agent.planner import make_plan,ClarificationNeeded


def test_empty_and_invalid_audio_are_rejected():
    for data in [b'',b'not a valid audio file']:
        with pytest.raises(SpeechError):
            decode_recording(data)


def test_silent_audio_is_not_hallucinated():
    target=io.BytesIO()
    with wave.open(target,'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(16000);f.writeframes(b'\0'*32000)
    with pytest.raises(SpeechError,match='audible speech'):
        decode_recording(target.getvalue())


def test_unavailable_speech_model_does_not_load_or_download(tmp_path):
    with pytest.raises(SpeechError,match='unavailable'):
        SpeechRecognizer(tmp_path)


def test_same_voice_submission_is_stable_but_edits_get_a_new_key():
    context={'url':'http://127.0.0.1:8766/'}
    assert submission_key('audio','Go back.',context)==submission_key('audio','Go back.',context)
    assert submission_key('audio','Go back.',context)!=submission_key('audio','Scroll up.',context)


def test_find_keeps_full_literal_query_separate_from_raw_slot():
    raw={'intent':'FIND_DOCUMENT','accepted':True,'slots':[{'type':'QUERY','text':'networks'}]}
    plan=make_plan('Find documents about neural networks.',raw,'http://127.0.0.1:8766/')
    assert plan['steps'][-1]['query']=='neural networks'
    assert raw['slots'][0]['text']=='networks'


def test_spoken_scroll_amount_is_not_silently_replaced():
    raw={'intent':'SCROLL','accepted':True,'slots':[{'type':'DIRECTION','text':'down'},{'type':'AMOUNT','text':'hundred pixels'}]}
    assert make_plan('Scroll down five hundred pixels.',raw)['steps'][0]['amount']==500
    with pytest.raises(ClarificationNeeded):
        make_plan('Scroll down -5 pixels.',raw)


@pytest.mark.parametrize('intent,command,expected_calls,expected_retries',[
    ('DOWNLOAD_FILE','Download the PDF.',1,0),
    ('OPEN_WEBSITE','Open http://127.0.0.1:8766/',3,2)])
def test_terminal_download_failure_is_not_repeated(monkeypatch,tmp_path,intent,command,expected_calls,expected_retries):
    from neuropilot.agent import executor
    from neuropilot.agent.trace import Trace
    class StubNLU:
        def predict(self,text):
            return {'intent':intent,'accepted':True,'slots':[],'confidence':0.99}
    monkeypatch.setattr(executor,'Trace',lambda root:Trace(tmp_path/'traces'))
    agent=executor.AgentExecutor(StubNLU())
    calls=[]
    def fail(*args,**kwargs):
        calls.append(1)
        raise ValueError('Controlled action failure')
    monkeypatch.setattr(agent,'_step',fail)
    monkeypatch.setattr(agent,'_capture',lambda *args:None)
    result=agent.run(command)
    assert result['status']=='failed'
    assert len(calls)==expected_calls
    assert result['retries']==expected_retries
