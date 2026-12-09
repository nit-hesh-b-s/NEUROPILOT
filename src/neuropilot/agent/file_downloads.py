"""Streaming approved file saves; never execute or extract downloaded content."""
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import ipaddress
from .executor import APPROVED_DOWNLOAD_ROOT,verify_pdf

SUPPORTED={'.pdf','.csv','.tsv','.json','.jsonl','.parquet','.zip','.gz','.doc','.docx','.txt','.md','.rtf','.odt','.xlsx','.xls','.pptx'}
MIME_EXT={'application/pdf':'.pdf','text/csv':'.csv','text/tab-separated-values':'.tsv','application/json':'.json',
'application/zip':'.zip','application/x-zip-compressed':'.zip','application/gzip':'.gz',
'application/msword':'.doc','application/vnd.openxmlformats-officedocument.wordprocessingml.document':'.docx',
'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet':'.xlsx','text/plain':'.txt'}


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        target=urllib.parse.urlparse(newurl)
        if target.scheme not in ['http','https'] or target.username or target.password:raise ValueError('Unsupported download redirect')
        original=urllib.parse.urlparse(req.full_url)
        # An approved public URL must not redirect into a local/private service.
        # Explicit loopback fixtures remain usable on the same host.
        if target.hostname!=original.hostname:
            local=target.hostname in ['localhost','localhost.localdomain']
            try:local=local or not ipaddress.ip_address(target.hostname).is_global
            except ValueError:pass
            if local:raise ValueError('Download redirect into a local/private network is refused')
        result=super().redirect_request(req,fp,code,msg,headers,newurl)
        if result and target.netloc!=urllib.parse.urlparse(req.full_url).netloc:
            for name in list(result.headers):
                if name.lower() in ['authorization','cookie']:result.remove_header(name)
        return result


def auth_headers(url):
    """Read optional configured credentials, never serialize them in traces or reports."""
    import os,base64
    host=urllib.parse.urlparse(url).hostname
    if host in ['kaggle.com','www.kaggle.com']:
        token=os.environ.get('KAGGLE_API_TOKEN')
        if token:return {'Authorization':'Bearer '+token}
        user=os.environ.get('KAGGLE_USERNAME');key=os.environ.get('KAGGLE_KEY')
        path=Path.home()/'.kaggle/kaggle.json'
        if not (user and key) and path.is_file():
            try:
                data=json.loads(path.read_text(encoding='utf-8'));user=data.get('username');key=data.get('key')
            except (OSError,ValueError):pass
        if user and key:return {'Authorization':'Basic '+base64.b64encode((user+':'+key).encode()).decode()}
    if host=='huggingface.co':
        token=os.environ.get('HF_TOKEN') or os.environ.get('HUGGING_FACE_HUB_TOKEN')
        if token:return {'Authorization':'Bearer '+token}
    return {}


def open_url(url,method='GET',timeout=25):
    parsed=urllib.parse.urlparse(url)
    if parsed.scheme not in ['http','https'] or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Only ordinary HTTP(S) file URLs are supported')
    try:address=ipaddress.ip_address(parsed.hostname)
    except ValueError:address=None
    if address and not address.is_global and not address.is_loopback:raise ValueError('Private/link-local downloads are not supported')
    headers={'User-Agent':'NeuroPilot-academic-prototype/1.0','Accept':'*/*',**auth_headers(url)}
    opener=urllib.request.build_opener(SafeRedirect())
    return opener.open(urllib.request.Request(url,headers=headers,method=method),timeout=timeout)


def extension(url,name='',mime=''):
    path=urllib.parse.unquote(urllib.parse.urlparse(url).path)
    for candidate in [name,path]:
        ext=Path(candidate).suffix.lower()
        if ext in SUPPORTED:return ext
    params=urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    fmt=(params.get('format') or params.get('file_type') or [''])[0].lower()
    if '.'+fmt in SUPPORTED:return '.'+fmt
    return MIME_EXT.get(mime.split(';')[0].lower())


def validate_file(path,expected=None):
    path=Path(path);ext=expected or path.suffix.lower();size=path.stat().st_size
    if size<1:raise ValueError('Downloaded file is empty')
    if ext not in SUPPORTED:raise ValueError('This file type is not supported')
    with path.open('rb') as f:head=f.read(512)
    if re.match(br'\s*(?:<!doctype\s+html|<html|<head|<body)',head,re.I):
        raise ValueError('Server returned an HTML/login/error page instead of the requested file')
    details={'bytes':size,'file_type':ext,'valid_file':True}
    if ext=='.pdf':details.update(verify_pdf(path),validation='PDF signature and document parser')
    elif ext in ['.zip','.docx','.xlsx','.pptx','.odt']:
        with zipfile.ZipFile(path) as archive:
            entries=archive.infolist()
            if len(entries)>20000 or sum(e.file_size for e in entries)>256*1024**2 or any(e.file_size>1024*1024 and e.file_size/max(1,e.compress_size)>1000 for e in entries):raise ValueError('Archive expansion exceeds validation limits')
            for e in entries:
                name=e.filename.replace('\\','/')
                if name.startswith('/') or '..' in name.split('/') or re.match(r'^[A-Za-z]:',name):
                    raise ValueError('Archive contains a path-traversal entry')
            required={'.docx':'word/document.xml','.xlsx':'xl/workbook.xml','.pptx':'ppt/presentation.xml','.odt':'content.xml'}
            if ext in required and required[ext] not in archive.namelist():raise ValueError('Office document structure does not match the expected type')
            bad=archive.testzip()
            if bad:raise ValueError('Archive CRC check failed')
            details.update(entries=len(entries),validation='ZIP directory, path safety and CRC checks; no extraction')
    elif ext in ['.doc','.xls']:
        if not head.startswith(bytes.fromhex('D0CF11E0A1B11AE1')):raise ValueError('Invalid legacy Office container signature')
        details['validation']='Legacy Office container signature; contents not executed'
    elif ext=='.parquet':
        if size<12:raise ValueError('Invalid Parquet footer length')
        with path.open('rb') as f:f.seek(-8,2);footer=f.read()
        metadata_bytes=int.from_bytes(footer[:4],'little')
        if not head.startswith(b'PAR1') or footer[4:]!=b'PAR1' or not 0<metadata_bytes<=size-12:raise ValueError('Invalid Parquet container signature or metadata length')
        try:
            import pyarrow.parquet as parquet
        except ImportError:
            details['validation']='Parquet signature and metadata bounds only; parser unavailable'
        else:
            meta=parquet.read_metadata(path)
            details.update(rows=meta.num_rows,columns=meta.num_columns,validation='Parquet footer/schema parser; row content not independently evaluated')
    elif ext=='.gz':
        expanded=0
        with gzip.open(path,'rb') as f:
            while True:
                block=f.read(65536)
                if not block:break
                expanded+=len(block)
                if expanded>256*1024**2:raise ValueError('Gzip expansion exceeds validation limit')
        details.update(expanded_bytes=expanded,validation='Gzip stream and CRC checks; no extraction')
    else:
        with path.open('r',encoding='utf-8-sig',errors='strict') as f:
            if ext=='.json':json.load(f)
            elif ext=='.jsonl':
                for index,line in enumerate(f):
                    if line.strip():json.loads(line)
                    if index>=100000:break
            elif ext in ['.csv','.tsv']:
                sample=f.read(1024*1024)
                rows=list(csv.reader(io.StringIO(sample),delimiter='\t' if ext=='.tsv' else ','))
                if len(rows)<2:raise ValueError('Dataset has no readable header and data rows')
                details.update(sample_rows=len(rows),sample_columns=len(rows[0]))
            else:
                text=f.read(1024*1024)
                if '\x00' in text:raise ValueError('Binary content returned for a text document')
                if ext=='.rtf' and not text.lstrip().startswith('{\\rtf'):raise ValueError('Invalid RTF header')
        details['validation']='Format/text validation (CSV/text sampled up to 1 MiB; JSONL up to 100,001 lines); not a scientific data-quality or malware assessment'
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(65536),b''):digest.update(chunk)
    details['sha256']=digest.hexdigest()
    return details


def _download_once(pending,approval):
    """Approval is bound to the exact URL, full destination and byte budget."""
    destination=Path(pending['destination']).resolve();root=APPROVED_DOWNLOAD_ROOT.resolve()
    if root not in destination.parents:raise ValueError('Destination is outside the approved download root')
    if not approval or approval.get('confirmed') is not True:raise ValueError('Explicit file confirmation is required')
    if approval.get('url')!=pending['url'] or approval.get('destination')!=str(destination):
        raise ValueError('Download URL or destination differs from the approved target')
    maximum=int(pending['max_bytes'])
    if not 1<=maximum<=1024**3:raise ValueError('Invalid file-size limit')
    if destination.exists():raise ValueError('Destination already exists; duplicate download refused')
    destination.parent.mkdir(parents=True,exist_ok=True)
    part=destination.with_name(destination.name+'.part')
    own_part=False
    own_destination=False
    try:
        with open_url(pending['url'],timeout=30) as response:
            mime=response.headers.get('Content-Type','').lower()
            if 'text/html' in mime:raise ValueError('Website returned HTML rather than a downloadable file; sign-in or verification may be required')
            length=int(response.headers.get('Content-Length','0') or 0)
            if length>maximum:raise ValueError('File exceeds the approved size limit')
            actual_ext=extension(pending['url'],response.headers.get('Content-Disposition',''),mime)
            if actual_ext and actual_ext!=pending['extension'] and actual_ext not in ['.zip','.txt']:
                raise ValueError('Response file type differs from the approved target')
            total=0
            with part.open('xb') as stream:
                own_part=True
                while True:
                    block=response.read(65536)
                    if not block:break
                    total+=len(block)
                    if total>maximum:raise ValueError('Transfer exceeded the approved size limit')
                    stream.write(block)
            if length and total!=length:raise ValueError('Incomplete download')
        checked=validate_file(part,pending['extension'])
        # Atomic exclusive destination creation; never overwrite a pre-existing file.
        with destination.open('xb') as target,part.open('rb') as source:
            own_destination=True
            import shutil;shutil.copyfileobj(source,target)
        return {'status':'verified','file_path':str(destination),'url':pending['url'],
                'verification':checked,'download_transport':'bounded HTTP streaming; no execution or extraction'}
    except urllib.error.HTTPError as exc:
        if exc.code in [401,403]:raise ValueError(f'Source requires authorization or denied access (HTTP {exc.code}); configure the source account if required') from exc
        raise ValueError(f'File request failed: HTTP {exc.code}') from exc
    except BaseException:
        if own_destination:destination.unlink(missing_ok=True)
        raise
    finally:
        if own_part:part.unlink(missing_ok=True)


def approved_download(pending,approval):
    """Retry a transient/truncated transfer once; URL, destination and budget stay identical."""
    errors=[]
    for attempt in range(2):
        try:
            result=_download_once(pending,approval)
            result['transfer_attempts']=attempt+1
            result['previous_transfer_errors']=errors
            return result
        except Exception as exc:
            transient=isinstance(exc,(urllib.error.URLError,TimeoutError,ConnectionError)) or str(exc)=='Incomplete download'
            if attempt or not transient or Path(pending['destination']).exists():raise
            errors.append(type(exc).__name__+': '+str(exc))
            import time;time.sleep(1)
