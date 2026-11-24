"""Shared deterministic dataset I/O, validation and budgeted HTTP acquisition."""
from __future__ import annotations
import hashlib
import json
import os
import shutil
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
INTENTS = ['OPEN_WEBSITE','SEARCH','FIND_DOCUMENT','DOWNLOAD_FILE','NAVIGATE_BACK','SCROLL','OUT_OF_SCOPE']
SLOTS = ['QUERY','WEBSITE','URL','TARGET','FILE_NAME','DESTINATION','DIRECTION','AMOUNT']
CLASSES = ['SEARCH_INPUT','BUTTON','LINK','TAB','MENU','DOWNLOAD_CONTROL']
SEED = 20261112

def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def write_json(path, obj):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding='utf-8')
    temp.replace(path)

def read_jsonl(path):
    if not Path(path).exists(): return []
    with Path(path).open(encoding='utf-8') as stream:
        return [json.loads(line) for line in stream if line.strip()]

def write_jsonl(path, records):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    with temp.open('w', encoding='utf-8', newline='\n') as stream:
        for row in records: stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    temp.replace(path)

def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''): h.update(block)
    return h.hexdigest()

def utcnow(): return datetime.now(timezone.utc).isoformat()

def canonical(text): return ' '.join(text.casefold().split()).rstrip('.!?')

def download(url, destination, *, expected_sha256=None, opener=None):
    """Atomic bounded download. Resume only with matching ETag/Last-Modified validator.

    Never append a full HTTP 200 to a partial file. Manifest includes failed attempts.
    The byte budget is shared across all artifacts, including incomplete transfers.
    """
    destination = Path(destination); destination.parent.mkdir(parents=True, exist_ok=True)
    manifest = ROOT/'data/interim/download_manifests/files.json'
    entries = read_json(manifest) if manifest.exists() else {}
    key = str(destination.relative_to(ROOT))
    previous = entries.get(key, {})
    if destination.exists():
        digest = sha256(destination)
        if previous.get('status') == 'complete' and previous.get('sha256') == digest and previous.get('url') == url:
            if expected_sha256 and digest != expected_sha256: raise ValueError('Publisher checksum mismatch')
            if expected_sha256:
                previous['publisher_checksum_verified']=True
                entries[key]=previous;write_json(manifest,entries)
            return destination
        raise FileExistsError(f'Unverified existing file preserved: {destination}')
    cfg = yaml.safe_load((ROOT/'configs/dataset_config.yaml').read_text())
    budget = cfg['raw_download_budget_bytes']
    part = destination.with_suffix(destination.suffix+'.part')
    state = part.with_suffix(part.suffix+'.json')
    resumable = read_json(state) if state.exists() else {}
    offset = part.stat().st_size if part.exists() else 0
    headers = {'User-Agent':'NeuroPilot-Academic-DatasetPreparation/1.0'}
    if offset and resumable.get('url') == url and resumable.get('validator'):
        headers.update({'Range': f'bytes={offset}-', 'If-Range': resumable['validator']})
    else: offset = 0
    row = {'url':url,'path':key,'status':'incomplete','started_at':utcnow(),
           'bytes_transferred':previous.get('bytes_transferred',0)}
    entries[key] = row; write_json(manifest, entries)
    open_http = opener or urllib.request.urlopen
    try:
        with open_http(urllib.request.Request(url, headers=headers), timeout=90) as response:
            status = getattr(response, 'status', 200)
            if status == 206:
                content_range = response.headers.get('Content-Range','')
                if not offset or not content_range.startswith(f'bytes {offset}-'):
                    raise ValueError('Invalid Content-Range on resumed download')
            else: offset = 0
            length = int(response.headers.get('Content-Length',0))
            already = sum(x.get('bytes_transferred',0) for x in entries.values())
            if already + length > budget: raise ValueError('Shared raw download budget exceeded')
            if shutil.disk_usage(ROOT).free - length < cfg['minimum_free_bytes']:
                raise ValueError('Insufficient free disk reserve')
            validator = response.headers.get('ETag') or response.headers.get('Last-Modified')
            write_json(state, {'url':url,'validator':validator})
            received = 0
            with part.open('ab' if offset else 'wb') as stream:
                while True:
                    block = response.read(1024*1024)
                    if not block: break
                    received += len(block)
                    row['bytes_transferred'] += len(block)
                    if already + received > budget: raise ValueError('Shared raw download budget exceeded')
                    stream.write(block)
            if length and received != length: raise IOError('Incomplete response')
            digest = sha256(part)
            if expected_sha256 and digest != expected_sha256: raise ValueError('Publisher checksum mismatch')
            part.replace(destination)
            state.unlink(missing_ok=True)
            row.update(status='complete',size=destination.stat().st_size,sha256=digest,
                       publisher_checksum_verified=bool(expected_sha256),completed_at=utcnow())
    except Exception as exc:
        row.update(error=f'{type(exc).__name__}: {exc}', partial_size=part.stat().st_size if part.exists() else 0)
        raise
    finally:
        entries[key] = row; write_json(manifest, entries)
    return destination

def get_json(url, path): return read_json(download(url,path))

def safe_generated(path, rows):
    """Preserve reviewed records and detect edits to even pending annotations."""
    path=Path(path);rows=list(rows)
    existing = read_jsonl(path)
    if any(r.get('review_status') == 'reviewed' for r in existing):
        raise FileExistsError(f'Reviewed annotations preserved: {path}')
    registry_path=ROOT/'data/interim/generated_artifacts.json'
    registry=read_json(registry_path) if registry_path.exists() else {}
    key=str(path.relative_to(ROOT))
    if path.exists():
        expected=registry.get(key,{}).get('sha256')
        if expected and sha256(path)!=expected:raise FileExistsError(f'Edited annotations preserved: {path}')
        if not expected and existing!=rows:raise FileExistsError(f'Untracked differing annotations preserved: {path}')
    write_jsonl(path,rows)
    registry[key]={'sha256':sha256(path),'registered_at':utcnow()}
    write_json(registry_path,registry)
