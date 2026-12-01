"""Hidden-key launcher tests use dummy credentials and never start a server or API call."""
import importlib.util
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import pytest

spec = importlib.util.spec_from_file_location('gemini_launcher',Path(__file__).resolve().parents[1]/'scripts/start_gemini.py')
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


def test_prompt_key_only_enters_child_environment(monkeypatch,capsys):
    monkeypatch.setattr(sys,'argv',['start_gemini.py'])
    monkeypatch.delenv('GEMINI_API_KEY',raising=False)
    monkeypatch.delenv('GOOGLE_API_KEY',raising=False)
    monkeypatch.setattr(launcher.getpass,'getpass',lambda *a:'explicit-unit-fixture-key')
    calls=[]
    def run(command,**kwargs):
        assert kwargs['env']['GEMINI_API_KEY']=='explicit-unit-fixture-key'
        assert 'explicit-unit-fixture-key' not in ' '.join(command)
        assert '.venv-gemini' in command[0]
        assert command[1:]==['-m','neuropilot.agent.console']
        assert kwargs['env']['NEUROPILOT_PORT']=='7861'
        calls.append(command)
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(launcher.subprocess,'run',run)
    assert launcher.main()==0 and len(calls)==1
    assert os.environ.get('GEMINI_API_KEY') is None
    assert 'explicit-unit-fixture-key' not in capsys.readouterr().out


@pytest.mark.parametrize('value',['',' ', 'invalid\nheader'])
def test_bad_key_does_not_start_server(monkeypatch,value):
    monkeypatch.setattr(sys,'argv',['start_gemini.py'])
    monkeypatch.setattr(launcher.getpass,'getpass',lambda *a:value)
    monkeypatch.setattr(launcher.subprocess,'run',lambda *a,**k:pytest.fail('No server allowed'))
    with pytest.raises(SystemExit):launcher.main()


def test_inherited_key_requires_explicit_opt_in(monkeypatch):
    monkeypatch.setattr(sys,'argv',['start_gemini.py','--use-existing-key'])
    monkeypatch.setenv('GEMINI_API_KEY','explicit-unit-existing-key')
    monkeypatch.setattr(launcher.getpass,'getpass',lambda *a:pytest.fail('No prompt with explicit reuse'))
    monkeypatch.setattr(launcher.subprocess,'run',lambda *a,**k:SimpleNamespace(returncode=0))
    assert launcher.main()==0
    assert os.environ['GEMINI_API_KEY']=='explicit-unit-existing-key'


def test_echoing_getpass_fallback_is_rejected(monkeypatch):
    monkeypatch.setattr(sys,'argv',['start_gemini.py'])
    def insecure(*a):raise launcher.getpass.GetPassWarning('explicit unit unavailable terminal')
    monkeypatch.setattr(launcher.getpass,'getpass',insecure)
    monkeypatch.setattr(launcher.subprocess,'run',lambda *a,**k:pytest.fail('No server allowed'))
    with pytest.raises(SystemExit):launcher.main()
