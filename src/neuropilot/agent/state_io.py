"""Atomic state replacement, with a short bound for Windows reader locks."""
import json
from pathlib import Path
import time
import uuid

def write_json(path,value):
    path=Path(path);temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        temp.write_text(json.dumps(value,indent=2),encoding='utf-8')
        for attempt in range(4):
            try:temp.replace(path);return
            except PermissionError:
                if attempt==3:raise
                time.sleep(.05*(attempt+1))
    finally:temp.unlink(missing_ok=True)
