"""Additive localhost React transport; existing console/planner/worker own behavior."""
import json
import secrets
import threading
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import FastAPI, Request, Response, HTTPException, UploadFile, File, Depends
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from . import console as core, presentation as view
from .collection_workflow import pending_targets, load, refresh

app=FastAPI(docs_url=None,redoc_url=None)
SESSIONS={}
GUARD=threading.RLock()
class Body(BaseModel):
    model_config=ConfigDict(extra='forbid')
    command:str=Field(default='',max_length=4000)
    ids:list[str]=Field(default_factory=list,max_length=50)
    approved:bool=False
    revision:int=0
    collection_id:str=Field(default='',pattern=r'^(?:[a-f0-9]{32})?$')

@app.middleware('http')
async def local_only(request,call_next):
    host=request.headers.get('host','').split(':')[0]
    if host not in ['127.0.0.1','localhost','testserver']:return Response(status_code=403)
    origin=request.headers.get('origin')
    if origin and (urlsplit(origin).netloc!=request.headers.get('host') and origin not in ['http://127.0.0.1:5173','http://localhost:5173']):return Response(status_code=403)
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Cache-Control']='no-store'
    return response

def session(request:Request):
    s=SESSIONS.get(request.cookies.get('np_session'))
    if not s:raise HTTPException(401,'Open the workspace again to start a local session.')
    if request.method!='GET' and not secrets.compare_digest(request.headers.get('x-np-token',''),s['token']):raise HTTPException(403,'Session token mismatch.')
    return s

def targets(s):
    r=s['result']
    if r.get('pending_download'):
        p=r['pending_download']
        return [{'id':'current_pdf','url':p['url'],'destination':p['destination'],'max_bytes':p.get('max_bytes',50*1024**2)}]
    return pending_targets(r) if 'children' in r else []

def snapshot(s):
    with GUARD:
        files=[];previous_keys={v:k for k,v in s['files'].items()};s['files']={}
        display_result=s['result']
        if display_result.get('pending_download'):
            p=display_result['pending_download']
            display_result={**display_result,'files':[{**p,'title':Path(p['destination']).name,
                'extension':'.pdf','approval_status':'pending','download_status':'pending'}]}
        for kind,paths in [('source',view.source_downloads(s['result'])),('report',view.exports(s['result']))]:
            for path in paths:
                key=previous_keys.get(path) or secrets.token_hex(12);s['files'][key]=path
                files.append({'kind':kind,'name':Path(path).name,'url':'/api/files/'+key})
        return {'token':s['token'],'busy':s['busy'],'revision':s['revision'],
                'result':s['result'],'prepared':s['prepared'],'events':s['events'][-100:],
                'rows':view.result_rows(s['result']),'fileRows':view.file_rows(display_result),
                'targets':targets(s),'files':files,'reasoning_configured':core.configured()}

@app.get('/api/session')
def begin(request:Request,response:Response):
    ident=request.cookies.get('np_session')
    with GUARD:
        if ident not in SESSIONS:
            ident=secrets.token_hex(16)
            SESSIONS[ident]={'id':ident,'token':secrets.token_hex(24),'busy':False,'revision':0,
                'result':{},'prepared':None,'events':[],'files':{},'cancel':False}
    response.set_cookie('np_session',ident,httponly=True,samesite='strict')
    return snapshot(SESSIONS[ident])

@app.get('/api/state')
def state(s=Depends(session)):return snapshot(s)

def reserve(s,body):
    with GUARD:
        if s['busy']:raise HTTPException(409,'A task is already running in this session.')
        if body.revision!=s['revision']:raise HTTPException(409,'The result changed. Refresh and review the current targets.')
        s.update(busy=True,cancel=False);s['revision']+=1

def execute(s,command=None,request=None):
    previous=s['result']
    try:
        if command is not None:
            s['result']={'status':'RUNNING','original_instruction':command,'browser_context':previous.get('browser_context',{})}
            s['prepared']=None;s['events']=[{'event':'interpreting_instruction'}]
            prepared=core.prepare(command,s['result']);s['prepared']=prepared
            if s['cancel']:raise ValueError('Stopped before browser execution.')
            s['events'].append({'event':'validated_plan_ready'})
            request=core.payload(prepared)
        for event,completed in core.worker(request,s['id']):
            s['events'].append(event)
            if completed is not None:
                if request.get('action')=='approve_download':
                    p=previous['pending_download']
                    completed={**previous,'pending_download':None,'status':completed['status'],'files':[
                        {'title':Path(p['destination']).name,'url':p['url'],'destination':p['destination'],
                         'approval_status':'approved','download_status':'verified','file_path':completed['file_path']}]}
                s['result']=core.retain_context(completed,previous)
            elif event.get('collection_state_path'):
                s['result']=core.retain_context(load(event['collection_state_path']),previous)
                s['result']['status']='RUNNING'
    except Exception as exc:
        s['result']={**s['result'],'status':'PARTIAL_SUCCESS' if view.records(s['result']) else 'FAILED','error':str(exc)}
    finally:
        with GUARD:s['busy']=False;s['revision']+=1

@app.post('/api/run',status_code=202)
def run(body:Body,s=Depends(session)):
    if not body.command.strip():raise HTTPException(422,'Enter an instruction.')
    reserve(s,body)
    threading.Thread(target=execute,args=(s,body.command),daemon=True).start()
    return {'accepted':True}

@app.post('/api/decision',status_code=202)
def decide(body:Body,s=Depends(session)):
    chosen=[t for t in targets(s) if t['id'] in body.ids]
    if not chosen or set(body.ids)!={t['id'] for t in chosen}:raise HTTPException(409,'Selected targets are no longer pending.')
    reserve(s,body)
    r=s['result']
    if r.get('pending_download'):
        if not body.approved:
            p=r['pending_download']
            r={**r,'pending_download':None,'status':'PARTIAL_SUCCESS','files':[{**p,'title':Path(p['destination']).name,
                'extension':'.pdf','approval_status':'cancelled','download_status':'cancelled'}]}
            s.update(result=r,busy=False);s['revision']+=1;return {'accepted':True}
        request={'action':'approve_download','pending':{**r['pending_download'],'stream_download':True},'user_confirmed':True}
    else:request={'action':'collection_batch','state_path':r['state_path'],'targets':chosen,'approved':body.approved,'user_confirmed':body.approved}
    threading.Thread(target=execute,args=(s,None,request),daemon=True).start()
    return {'accepted':True}

@app.post('/api/stop')
def stop(s=Depends(session)):
    s['cancel']=True
    return {'message':core.stop(s['id'])}

@app.post('/api/restore')
def restore(body:Body,s=Depends(session)):
    if not body.collection_id:raise HTTPException(422,'Enter the collection ID.')
    with GUARD:
        if s['busy']:raise HTTPException(409,'Wait for the running task.')
        try:r=refresh(load(core.ROOT/'artifacts/collections'/body.collection_id/'state.json'))
        except Exception:raise HTTPException(404,'Saved collection unavailable or invalid.')
        s.update(result=r,prepared=None,events=[{'event':'loaded_recorded_collection_no_new_execution'}]);s['revision']+=1
    return snapshot(s)

@app.post('/api/transcribe')
async def transcribe(audio:UploadFile=File(...),s=Depends(session)):
    from .voice import SpeechRecognizer,MAX_AUDIO_BYTES
    data=await audio.read(MAX_AUDIO_BYTES+1)
    if len(data)>MAX_AUDIO_BYTES:raise HTTPException(413,'Recording exceeds 10 MiB.')
    try:return {'text':await __import__('asyncio').to_thread(lambda:SpeechRecognizer().transcribe(data)['text'])}
    except ValueError as exc:raise HTTPException(422,str(exc))

@app.get('/api/files/{key}')
def file(key:str,s=Depends(session)):
    path=s['files'].get(key)
    allowed=view.source_downloads(s['result'])+view.exports(s['result'])
    if path not in allowed or not path:raise HTTPException(404,'File is not available in this session.')
    return FileResponse(path,filename=Path(path).name)

@app.get('/api/metrics')
def metrics(s=Depends(session)):
    paths={'bilstm_validation':'artifacts/phase2/bilstm_s2/evaluation_val.json','yolo_validation':'artifacts/phase2/yolo_pre_v1/evaluation_val/metrics.json'}
    return {k:json.loads((core.ROOT/p).read_text()) for k,p in paths.items() if (core.ROOT/p).is_file()}

dist=core.ROOT/'frontend/dist'
if dist.is_dir():app.mount('/',StaticFiles(directory=dist,html=True),name='react')
