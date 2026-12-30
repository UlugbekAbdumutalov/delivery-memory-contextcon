import copy
import hashlib
import io
from urllib.parse import quote
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, Request, UploadFile, File, HTTPException, Depends
from fastapi.responses import FileResponse, Response
from sqlalchemy import select, func, update
from sqlalchemy.exc import IntegrityError
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from . import config, storage
from .db import Session, Case, Source, Fact, Snapshot, Job, Audit, audit, uid, stamp
from .contracts import CreateCase, EditCase, Revision, ApprovePacket, FactInput, ApproveFact, SessionInput, Redactions
from .parser import sniff, FormatError, MAX_BYTES
from .service import case_for, case_json, sources_for, fact_json, revise, enqueue, ensure_source_links, run_reconciliation, approve_packet
from .exports import json_packet, pdf_packet, redacted_snapshot

@asynccontextmanager
async def lifespan(app):
    config.validate_startup()
    if not config.HOSTED_DEMO: config.STORAGE.mkdir(parents=True,exist_ok=True)
    yield

app=FastAPI(title='Delivery Memory API',version='0.1.0',lifespan=lifespan)
app.add_middleware(SessionMiddleware,secret_key=config.SESSION_SECRET or 'invalid-unconfigured-session-secret',same_site='strict',https_only=config.HOSTED_DEMO,max_age=8*60*60,session_cookie='dm_session')
app.add_middleware(TrustedHostMiddleware,allowed_hosts=[h for h in config.trusted_hosts() if h])
limits=defaultdict(deque)

@app.middleware('http')
async def safety(request,call_next):
    if request.method not in ('GET','HEAD','OPTIONS'):
        origin=request.headers.get('origin')
        if origin and origin not in config.allowed_origins():
            return Response('Origin refused',status_code=403)
        if request.headers.get('content-length') and int(request.headers['content-length'])>MAX_BYTES+65536:
            return Response('Upload limit exceeded',status_code=413)
        key=request.client.host if request.client else 'local'; bucket=limits[key]; now=time.monotonic()
        while bucket and now-bucket[0]>60: bucket.popleft()
        if len(bucket)>=120: return Response('Rate limit; retry in a minute',status_code=429)
        bucket.append(now)
    response=await call_next(request)
    if config.HOSTED_DEMO and response.status_code < 400 and request.session.get('user'):
        # Bounded fixture-only work finishes inside a request, never after a function exits.
        from .worker import process_one
        for _ in range(5):
            if not await process_one(request.session['user']['workspace_id']): break
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Cache-Control']='no-store'
    response.headers['Referrer-Policy']='same-origin'
    return response

def identity(request:Request):
    user=request.session.get('user')
    if not user: raise HTTPException(401,'Start a local demo session first.')
    if config.HOSTED_DEMO:
        from .sandbox import active
        sandbox_id=request.session.get('sandbox_id')
        if not sandbox_id or not active(sandbox_id) or user['workspace_id'] not in (f'guest-{sandbox_id}-north',f'guest-{sandbox_id}-south'):
            raise HTTPException(401,'Your demo expired. Start a fresh session.')
    if request.method not in ('GET','HEAD') and request.headers.get('x-csrf-token')!=request.session.get('csrf'):
        raise HTTPException(403,'Invalid session request token')
    if config.HOSTED_DEMO and request.method not in ('GET','HEAD') and not request.url.path.endswith('/session'):
        with Session() as s:
            if s.scalar(select(func.count()).select_from(Audit).where(Audit.workspace_id==user['workspace_id'])) >= 250:
                raise HTTPException(429,'This fictional sandbox reached its review-history limit. Start a fresh demo after it expires.')
    return user

def approver(user=Depends(identity)):
    if user['role']!='approver': raise HTTPException(403,'Approver role required')
    return user

@app.get('/health')
def health():
    with Session() as s: s.execute(select(1))
    return dict(status='ok',context_mode=config.CONTEXT_MODE,agent_mode=config.AGENT_MODE,demo_only=True)

@app.get('/session')
def get_session(request:Request):
    user=request.session.get('user')
    if config.HOSTED_DEMO and user:
        from .sandbox import active
        if not active(request.session.get('sandbox_id')): request.session.clear(); user=None
    return dict(user=user,csrf=request.session.get('csrf'),context_mode=config.CONTEXT_MODE,agent_mode=config.AGENT_MODE,timezone=config.TIMEZONE,currency=config.CURRENCY,demo_only=True,hosted_demo=config.HOSTED_DEMO)

@app.post('/session')
def login(body:SessionInput,request:Request):
    if not config.DEMO: raise HTTPException(403,'Demo sign-in disabled')
    sandbox_id=None; workspace=body.workspace
    if config.HOSTED_DEMO:
        from .sandbox import begin
        sandbox_id,workspace=begin(request.session.get('sandbox_id'),'north' if body.workspace=='demo-north' else 'south')
    request.session.clear()
    if sandbox_id: request.session['sandbox_id']=sandbox_id
    request.session['user']=dict(id=f"demo-{body.role}",name='Demo approver' if body.role=='approver' else 'Demo reviewer',role=body.role,workspace_id=workspace)
    request.session['csrf']=uid()
    return get_session(request)

@app.delete('/session')
def logout(request:Request,user=Depends(identity)):
    request.session.clear(); return dict(ok=True)

@app.get('/cases')
def cases(user=Depends(identity)):
    with Session() as s:
        rows=s.scalars(select(Case).where(Case.workspace_id==user['workspace_id']).order_by(Case.updated_at.desc()))
        return [dict(id=c.id,revision=c.revision,**c.data,source_count=s.scalar(select(func.count()).select_from(Source).where(Source.case_id==c.id))) for c in rows]

@app.post('/cases',status_code=201)
def create_case(body:CreateCase,user=Depends(identity)):
    with Session.begin() as s:
        count=s.scalar(select(func.count()).select_from(Case).where(Case.workspace_id==user['workspace_id']))
        if count>=50: raise HTTPException(429,'Local demo case quota reached')
        c=Case(id=uid(),workspace_id=user['workspace_id'],data=dict(reference=f'DM-{count+1:04}',title=body.title,authority=body.authority,state='draft',approval=None,result=None,
            fields=dict(scope=body.scope.model_dump(mode='json'),dispatched=None,dispatch_unit='case',dispatch_source_id='',receipts=[],fields_reviewed=False)))
        s.add(c); s.flush(); audit(s,c.workspace_id,c.id,'case_created',user['id'],'Created investigation with declared reviewer authority.')
        return case_json(s,c)

@app.get('/cases/{case_id}')
def get_case(case_id:str,user=Depends(identity)):
    with Session() as s: return case_json(s,case_for(s,case_id,user['workspace_id']))

@app.put('/cases/{case_id}/fields')
def edit_case(case_id:str,body:EditCase,user=Depends(identity)):
    with Session.begin() as s:
        c=case_for(s,case_id,user['workspace_id'])
        fields=body.model_dump(mode='json',exclude={'revision','reason'})
        ensure_source_links(s,c,fields)
        data=copy.deepcopy(c.data); before=data['fields']; data.update(fields=fields,state='reopened' if data.get('approval') else 'needs_review',approval=None,result=None)
        revise(s,c,body.revision,data)
        audit(s,c.workspace_id,c.id,'fields_reviewed',user['id'],body.reason,revision=c.revision,before=before,after=fields)
        return case_json(s,c)

@app.post('/cases/{case_id}/sources',status_code=202)
async def upload_source(case_id:str,request:Request,file:UploadFile=File(...),user=Depends(identity)):
    raw=await file.read(MAX_BYTES+1)
    filename=Path((file.filename or 'upload').replace('\\','/')).name[:120]
    if config.HOSTED_DEMO:
        from .seed import fictional_documents
        known={hashlib.sha256(value).hexdigest() for value in fictional_documents().values()}
        if hashlib.sha256(raw).hexdigest() not in known:
            raise HTTPException(422,'This public demo accepts only the supplied fictional sample documents. Do not upload real records.')
    try: mime=sniff(filename,raw)
    except FormatError as e: raise HTTPException(422,str(e))
    digest=hashlib.sha256(raw).hexdigest()
    with Session.begin() as s:
        c=case_for(s,case_id,user['workspace_id'])
        old=s.scalar(select(Source).where(Source.case_id==c.id,Source.digest==digest,Source.workspace_id==c.workspace_id))
        if old: return dict(id=old.id,duplicate=True,message='Identical bytes already linked; no receipt event added.')
        if len(sources_for(s,c))>=25: raise HTTPException(429,'25-source case quota reached')
        active=s.scalar(select(func.count()).select_from(Job).where(Job.workspace_id==c.workspace_id,Job.status.in_(['queued','running'])))
        if active>=30: raise HTTPException(429,'Workspace job quota reached; wait for processing')
        total_bytes=sum(int(row.data.get('size',0)) for row in s.scalars(select(Source).where(Source.workspace_id==c.workspace_id)))
        if total_bytes+len(raw)>200*1024*1024: raise HTTPException(429,'Workspace storage quota reached')
        source_id=uid(); key=uid()
        storage.put(s,key,c.workspace_id,raw)
        doc=Source(id=source_id,workspace_id=c.workspace_id,case_id=c.id,digest=digest,filename=filename,mime=mime,storage_key=key,
            data=dict(state='queued',size=len(raw),uploader=user['id'],version=1,anchors=[],text='',fields={},kind='pending'))
        s.add(doc)
        enqueue(s,c.workspace_id,c.id,'parse',f'parse:{source_id}:1',dict(source_id=source_id))
        data=copy.deepcopy(c.data); data.update(state='processing',approval=None,result=None)
        revise(s,c,c.revision,data)
        audit(s,c.workspace_id,c.id,'source_uploaded',user['id'],'Private source queued for bounded extraction.',source_ids=[source_id],revision=c.revision)
        try: s.flush()
        except IntegrityError: raise HTTPException(409,'Concurrent identical upload. Reload sources.')
        return dict(id=source_id,duplicate=False,state='queued')

@app.get('/sources/{source_id}/file')
def source_file(source_id:str,user=Depends(identity)):
    with Session() as s:
        row=s.scalar(select(Source).where(Source.id==source_id,Source.workspace_id==user['workspace_id']))
        if not row: raise HTTPException(404,'Source not found')
        try: raw=storage.get(s,row.storage_key,row.workspace_id)
        except FileNotFoundError: raise HTTPException(404,'Source bytes unavailable')
        return Response(raw,media_type=row.mime,headers={'Content-Security-Policy':"default-src 'none'; sandbox",'Content-Disposition':"inline; filename*=UTF-8''"+quote(row.filename,safe='')})

@app.post('/cases/{case_id}/reconcile')
async def reconcile_case(case_id:str,body:Revision,user=Depends(identity)):
    with Session.begin() as s:
        c=case_for(s,case_id,user['workspace_id'])
        if c.revision!=body.revision: raise HTTPException(409,'Stale revision')
        if any(d.data.get('state') in ('queued','running') for d in sources_for(s,c)): raise HTTPException(409,'Wait for source processing')
        await run_reconciliation(s,c,uid())
        return case_json(s,c)

@app.post('/cases/{case_id}/approve')
def approve(case_id:str,body:ApprovePacket,user=Depends(approver)):
    with Session.begin() as s:
        c=case_for(s,case_id,user['workspace_id'])
        snapshot_id=approve_packet(s,c,body.revision,user['id'],body.acknowledge_unknowns)
        return dict(snapshot_id=snapshot_id,revision=body.revision)

@app.get('/snapshots/{snapshot_id}')
def snapshot(snapshot_id:str,user=Depends(identity)):
    with Session() as s:
        row=s.scalar(select(Snapshot).where(Snapshot.id==snapshot_id,Snapshot.workspace_id==user['workspace_id']))
        if not row: raise HTTPException(404,'Snapshot not found')
        return row.data

@app.get('/snapshots/{snapshot_id}/export/{format}')
def export(snapshot_id:str,format:str,user=Depends(identity)):
    data=snapshot(snapshot_id,user)
    if format not in ('pdf','json'): raise HTTPException(404,'Supported exports: PDF, JSON')
    content=pdf_packet(data) if format=='pdf' else json_packet(data)
    return Response(content,media_type='application/pdf' if format=='pdf' else 'application/json',headers={'Content-Disposition':f'attachment; filename="{data["case_reference"]}-r{data["revision"]}.{format}"'})

@app.get('/facts')
def list_facts(user=Depends(identity)):
    with Session() as s: return [fact_json(row) for row in s.scalars(select(Fact).where(Fact.workspace_id==user['workspace_id']))]

@app.post('/snapshots/{snapshot_id}/redacted-export/{format}')
def redacted_export(snapshot_id:str,format:str,body:Redactions,user=Depends(identity)):
    if format not in ('pdf','json'): raise HTTPException(404,'Supported exports: PDF, JSON')
    original=snapshot(snapshot_id,user)
    derivative=redacted_snapshot(original,body.terms)
    content=pdf_packet(derivative) if format=='pdf' else json_packet(derivative)
    with Session.begin() as s:
        audit(s,user['workspace_id'],original['case_id'],'redacted_export',user['id'],'Generated derivative with exact selected strings removed.',snapshot_id=snapshot_id,term_count=len(body.terms),format=format)
    return Response(content,media_type='application/pdf' if format=='pdf' else 'application/json',headers={'Content-Disposition':f'attachment; filename="redacted-packet-r{original["revision"]}.{format}"'})

@app.post('/facts',status_code=201)
def create_fact(body:FactInput,user=Depends(identity)):
    with Session.begin() as s:
        c=case_for(s,body.case_id,user['workspace_id'])
        versions={f'{d.id}:1' for d in sources_for(s,c) if d.data.get('state')=='succeeded'}
        if body.source_document_version not in versions: raise HTTPException(422,'Fact must cite a processed immutable source in this case')
        source_id=body.source_document_version.rsplit(':',1)[0]
        source=s.get(Source,source_id)
        if body.source_anchor not in [a['anchor'] for a in source.data.get('anchors',[])]: raise HTTPException(422,'Select an existing source anchor')
        if body.supersedes:
            previous=s.get(Fact,body.supersedes)
            if not previous or previous.workspace_id!=c.workspace_id: raise HTTPException(404,'Previous fact not found')
        row=Fact(id=uid(),workspace_id=c.workspace_id,status='candidate',data=dict(body.model_dump(mode='json'),fact_type='unit_conversion',created_by=user['id'],created_at=stamp()))
        s.add(row); s.flush()
        audit(s,c.workspace_id,c.id,'learning_candidate',user['id'],'Created unapproved scoped conversion candidate.',fact_ids=[row.id])
        return fact_json(row)

@app.post('/facts/{fact_id}/approve')
def approve_fact(fact_id:str,body:ApproveFact,user=Depends(approver)):
    if not body.share_confirmed: raise HTTPException(422,'Confirm team visibility and promotion from private memory before approving publication')
    with Session.begin() as s:
        row=s.scalar(select(Fact).where(Fact.id==fact_id,Fact.workspace_id==user['workspace_id']).with_for_update())
        if not row: raise HTTPException(404,'Fact not found')
        if row.revision!=body.revision or row.status!='candidate': raise HTTPException(409,'Fact already changed')
        data=copy.deepcopy(row.data); data.update(approval_id=uid(),approved_by=user['id'],approved_at=stamp(),share_confirmed=True)
        if data.get('supersedes'):
            previous=s.scalar(select(Fact).where(Fact.id==data['supersedes'],Fact.workspace_id==row.workspace_id).with_for_update())
            if previous:
                previous.status='superseded'; previous.revision+=1
        row.data=data; row.status='approved_local'
        enqueue(s,row.workspace_id,data['case_id'],'publish',f'publish:{row.id}:{row.revision}',dict(fact_id=row.id,canonical_revision=row.revision,stage='candidate'))
        audit(s,row.workspace_id,data['case_id'],'fact_approved',user['id'],'Human approved exact conversion scope and team publication.',fact_ids=[row.id],approval_id=data['approval_id'])
        return fact_json(row)

@app.get('/cases/{case_id}/activity')
def activity(case_id:str,user=Depends(identity)):
    with Session() as s:
        case_for(s,case_id,user['workspace_id'])
        return [dict(id=x.id,at=x.created_at.isoformat(),**x.data) for x in s.scalars(select(Audit).where(Audit.case_id==case_id,Audit.workspace_id==user['workspace_id']).order_by(Audit.created_at.desc()))]

@app.get('/integration')
def integration(user=Depends(identity)):
    with Session() as s:
        jobs=list(s.scalars(select(Job).where(Job.workspace_id==user['workspace_id'])))
        return dict(context_mode=config.CONTEXT_MODE,agent_mode=config.AGENT_MODE,
            state='Fixture only' if config.CONTEXT_MODE=='fixture' else 'Configured, not tested' if config.CONTEXT_MODE=='live' else 'Degraded',
            live_cross_agent_verified=False,
            jobs=[dict(id=j.id,kind=j.kind,status=j.status,attempts=j.attempts,message=j.data.get('error')) for j in jobs],
            limits=dict(file_mib=5,pdf_pages=10,sources_per_case=25,cases_per_workspace=50,active_jobs=30),
            message='Fixture persistence demonstrates the domain workflow. Live Meko recall and live model behavior are not verified.' if config.CONTEXT_MODE=='fixture' else 'Inspect live smoke receipts; configuration alone does not establish successful retrieval.')

@app.get('/demo/fixtures/{name}')
def fixture_download(name:str,user=Depends(identity)):
    from .seed import fictional_documents
    documents=fictional_documents()
    if name not in documents: raise HTTPException(404,'Fixture not found')
    return Response(documents[name],media_type='text/csv' if name.endswith('.csv') else 'application/pdf',headers={'Content-Disposition':f'attachment; filename="{name}"'})
