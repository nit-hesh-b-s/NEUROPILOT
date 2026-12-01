"""Private per-console-session cookie/local-storage persistence, never logged/exported."""
import os
from pathlib import Path
import re
from .nlu import ROOT

def state_path():
    ident=os.environ.get('NEUROPILOT_BROWSER_SESSION','')
    if not ident:return None
    if not re.fullmatch('[a-f0-9]{32}',ident):raise ValueError('Invalid browser session identity')
    return ROOT/'artifacts/browser_sessions'/ident/'storage.json'

def new_context(browser,**options):
    path=state_path()
    if path and path.is_file():options['storage_state']=str(path)
    return browser.new_context(**options)

def persist(context):
    path=state_path()
    if path and context:
        path.parent.mkdir(parents=True,exist_ok=True)
        temp=path.with_suffix('.tmp')
        context.storage_state(path=str(temp));temp.replace(path)
