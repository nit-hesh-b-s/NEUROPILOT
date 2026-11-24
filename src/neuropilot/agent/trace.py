"""Append real events and measured durations to a per-run JSONL trace."""
from pathlib import Path
from datetime import datetime,timezone
import json
import time
import uuid


class Trace:
    def __init__(self, root):
        self.directory=Path(root)/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')+'_'+uuid.uuid4().hex[:8])
        self.directory.mkdir(parents=True,exist_ok=False)
        self.path=self.directory/'trace.jsonl'
        self.started=time.perf_counter()

    def emit(self,event,**fields):
        row={'timestamp':datetime.now(timezone.utc).isoformat(),
             'elapsed_seconds':time.perf_counter()-self.started,'event':event,**fields}
        with self.path.open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(row,ensure_ascii=False,default=str)+'\n')
        return row
