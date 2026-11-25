"""Bounded streaming ZIP transfers and structural verification. No archive extraction."""
from pathlib import Path
import hashlib
import re
import shutil
import time
import urllib.error
import urllib.request
import uuid
import zipfile

MAX_ZIP_BYTES=1024*1024*1024
RESERVE_BYTES=3*1024*1024*1024


def verify_zip(path):
    path=Path(path)
    if not path.is_file() or path.stat().st_size==0 or not zipfile.is_zipfile(path):
        raise ValueError('Downloaded content is not a valid ZIP archive')
    with zipfile.ZipFile(path) as archive:
        entries=archive.infolist()
        if not entries or len(entries)>100000:raise ValueError('Archive has an invalid number of entries')
        expanded=sum(i.file_size for i in entries)
        checked=expanded<=50*1024*1024
        if checked:
            broken=archive.testzip()
            if broken:raise ValueError('Archive CRC check failed: '+broken)
    with path.open('rb') as stream:sha=hashlib.file_digest(stream,'sha256').hexdigest()
    return {'bytes':path.stat().st_size,'entries':len(entries),'valid_zip':True,
        'crc_checked':checked,'extracted':False,'sha256':sha}


def stream_zip(pending,folder):
    folder=Path(folder).resolve();folder.mkdir(parents=True,exist_ok=True)
    limit=min(int(pending.get('max_bytes',MAX_ZIP_BYTES)),MAX_ZIP_BYTES)
    expected=int(pending.get('expected_bytes') or 0)
    free=shutil.disk_usage(folder).free
    if expected>limit:raise ValueError('Dataset exceeds the 1 GiB per-file limit; choose a smaller dataset.')
    if free-expected<RESERVE_BYTES:raise ValueError('Not enough free space while retaining the 3 GiB reserve.')
    name=re.sub(r'[^A-Za-z0-9._-]','_',pending.get('filename') or 'dataset.zip')
    if not name.lower().endswith('.zip'):name+='.zip'
    final=(folder/(uuid.uuid4().hex[:8]+'_'+name)).resolve()
    if folder not in final.parents:raise ValueError('Dataset destination escaped the approved folder')
    partial=final.with_suffix(final.suffix+'.part')
    started=time.monotonic();written=0
    request=urllib.request.Request(pending['url'],headers={'Accept':'application/zip,application/octet-stream'})
    try:
        with urllib.request.urlopen(request,timeout=30) as response:
            length=int(response.headers.get('Content-Length','0') or 0)
            if length>limit:raise ValueError('Dataset exceeds the 1 GiB per-file limit.')
            if free-length<RESERVE_BYTES:raise ValueError('Insufficient free disk space for this dataset.')
            with partial.open('xb') as stream:
                while True:
                    if time.monotonic()-started>600:raise TimeoutError('Dataset transfer exceeded ten minutes; partial file retained')
                    block=response.read(1024*1024)
                    if not block:break
                    written+=len(block)
                    if written>limit or free-written<RESERVE_BYTES:raise ValueError('Dataset transfer exceeded the configured size or disk-space limit.')
                    stream.write(block)
    except urllib.error.HTTPError as exc:
        if exc.code in [401,403]:raise ValueError('Kaggle requires authorization for this dataset or denied the request. No credentials or access checks were bypassed.') from exc
        raise ValueError('Dataset request failed: HTTP '+str(exc.code)) from exc
    checked=verify_zip(partial)
    partial.replace(final)
    return str(final),checked
