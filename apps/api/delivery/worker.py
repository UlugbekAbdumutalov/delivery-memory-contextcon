import asyncio
import copy
import json
import os
import subprocess
import sys
import time
from contextvars import ContextVar
from datetime import timedelta
from sqlalchemy import select, or_, and_
from .db import Session, Job, Source, Case, Fact, now, stamp, audit, uid
from .config import STORAGE, HOSTED_DEMO
from .context import get_context, ContextUnavailable
from .service import revise, fact_json

LEASE_SECONDS=90
MAX_ATTEMPTS=3
LEASE_OWNER=ContextVar('lease_owner',default=None)

class LeaseLost(RuntimeError): pass

def check_lease(job):
    if not job or job.status!='running' or job.data.get('lease_owner')!=LEASE_OWNER.get():
        raise LeaseLost('Job lease changed; stale worker writes refused.')

def claim(workspace=None):
    with Session.begin() as s:
        query=select(Job).where(Job.attempts<MAX_ATTEMPTS,
            or_(and_(Job.status=='queued',Job.available_at<=now()),and_(Job.status=='running',Job.lease_until<now())))
        if workspace: query=query.where(Job.workspace_id==workspace)
        j=s.scalar(query.order_by(Job.available_at).with_for_update(skip_locked=True).limit(1))
        if not j: return None
        if j.data.get('external_inflight'):
            j.status='needs_review'; j.data=dict(j.data,error='External write outcome is uncertain after interruption. Inspect the configured datapack before retrying; no duplicate write was attempted.')
            return None
        j.status='running'; j.attempts+=1; j.lease_until=now()+timedelta(seconds=LEASE_SECONDS)
        token=uid();j.data=dict(j.data,lease_owner=token)
        return j.id,token

def checkpoint(job_id, **data):
    with Session.begin() as s:
        j=s.scalar(select(Job).where(Job.id==job_id).with_for_update());check_lease(j)
        j.data=dict(j.data,**data)
        j.lease_until=now()+timedelta(seconds=LEASE_SECONDS)

def parse_document(job_id):
    with Session() as s:
        job=s.get(Job,job_id)
        if not job: raise LeaseLost('Job expired or was removed.')
        doc=s.get(Source,job.data['source_id'])
        filename=doc.filename; path=str(STORAGE/doc.storage_key)
    if HOSTED_DEMO:
        # Public API permits only byte-identical packaged fixtures, never arbitrary PDFs.
        from .storage import get
        from .parser import parse
        with Session() as s:
            doc=s.get(Source,job.data['source_id'])
            parsed=parse(filename,get(s,doc.storage_key,doc.workspace_id))
    else:
        result=subprocess.run([sys.executable,'-m','delivery.parse_job',filename,path],capture_output=True,text=True,timeout=25,encoding='utf-8',env={**os.environ,'PYTHONIOENCODING':'utf-8'})
        try: parsed=json.loads(result.stdout)
        except ValueError: raise RuntimeError('Parser returned no valid result')
        if result.returncode or parsed.get('error'): raise RuntimeError(parsed.get('error','Parser failed'))
    with Session.begin() as s:
        job=s.get(Job,job_id); doc=s.get(Source,job.data['source_id']); case=s.scalar(select(Case).where(Case.id==job.case_id).with_for_update())
        check_lease(job)
        if doc.data.get('state')=='succeeded': return
        doc.data=dict(doc.data,**parsed,state='succeeded',processing_version='parser/1')
        data=copy.deepcopy(case.data); fields=data['fields']
        if parsed['kind']=='dispatch':
            if fields.get('dispatch_source_id'):
                doc.data=dict(doc.data,warning='A dispatch is already linked. Reviewer must select the intended source; quantities were not overwritten.')
            else:
                fields.update(parsed['fields'],dispatch_source_id=doc.id,fields_reviewed=False)
        elif parsed['kind']=='receipt':
            receipt=dict(parsed['fields'],source_id=doc.id)
            if any(r['event_id']==receipt['event_id'] for r in fields['receipts']):
                doc.data=dict(doc.data,warning='This event ID is already linked. Revision or near-duplicate requires review; event not counted twice.')
            else: fields['receipts'].append(receipt)
        fields['fields_reviewed']=False
        data.update(state='needs_review',result=None,approval=None)
        revise(s,case,case.revision,data)
        audit(s,job.workspace_id,case.id,'intake_parsed','intake','Parsed supported fields as unapproved candidates.',operation_id=job.operation_id,source_ids=[doc.id],revision=case.revision,parser='parser/1')

async def publish(job_id):
    with Session() as s:
        job=s.get(Job,job_id)
        if not job: raise LeaseLost('Job expired or was removed.')
        row=s.get(Fact,job.data['fact_id'])
        if row.revision!=job.data['canonical_revision'] or row.status not in ('approved_local','published'): return
        fact=fact_json(row); data=copy.deepcopy(job.data)
    store=get_context(); session_id=f"publish:{fact['fact_id']}:{fact['canonical_revision']}"
    if not data.get('candidate_id'):
        checkpoint(job_id,external_inflight=True)
        try: candidate=await store.save_candidate_learning(fact,session_id)
        except ContextUnavailable:
            # Discovery/pre-call failures and uncertain side effects are conservatively held for inspection.
            raise
        checkpoint(job_id,candidate_id=candidate['id'],external_inflight=False,stage='promote')
        data['candidate_id']=candidate['id']
    if not data.get('publication'):
        checkpoint(job_id,external_inflight=True)
        publication=await store.publish_approved_learning(fact,data['candidate_id'],session_id)
        checkpoint(job_id,publication=publication,external_inflight=False,stage='verify')
        data['publication']=publication
    publication=data['publication']
    if publication.get('mode')=='live':
        recalled=await store.get_approved_learning(fact['workspace_id'],fact['fact_id'],f"verify:{uid()}")
        if not recalled or recalled.get('canonical_revision')!=fact['canonical_revision']:
            raise RuntimeError('Promotion sent; collective search has not yet confirmed this revision. Publication remains pending.')
        publication=dict(publication,shared=True,verification_pending=False,retrieval_reference=recalled.get('retrieval_reference'))
    with Session.begin() as s:
        check_lease(s.scalar(select(Job).where(Job.id==job_id).with_for_update()))
        row=s.scalar(select(Fact).where(Fact.id==fact['fact_id']).with_for_update())
        if row.revision!=fact['canonical_revision'] or row.status not in ('approved_local','published'): return
        row.status='published'; row.data=dict(row.data,publication=publication,published_at=stamp())
        audit(s,row.workspace_id,row.data['case_id'],'fact_published','worker','Fixture context persisted.' if publication['mode']=='fixture' else 'Meko promotion retrieved through collective knowledge search.',operation_id=f'published:{row.id}:{row.revision}',fact_ids=[row.id],publication_id=publication['id'],mode=publication['mode'])

async def process_one(workspace=None):
    claimed=claim(workspace)
    if not claimed: return False
    job_id,token=claimed
    LEASE_OWNER.set(token)
    try:
        with Session() as s:
            job=s.get(Job,job_id)
            if not job: return True
            kind=job.kind; data=copy.deepcopy(job.data)
        if kind=='parse': await asyncio.to_thread(parse_document,job_id)
        elif kind=='publish': await publish(job_id)
        elif kind=='agent_event':
            await get_context().record_agent_event(data['event'],data['session_id'],data['role'])
        else: raise RuntimeError('Unsupported job type')
        with Session.begin() as s:
            job=s.scalar(select(Job).where(Job.id==job_id).with_for_update());check_lease(job)
            job.status='succeeded'; job.lease_until=None
    except LeaseLost:
        return True
    except Exception as e:
        with Session.begin() as s:
            job=s.scalar(select(Job).where(Job.id==job_id).with_for_update())
            if not job or job.status!='running' or job.data.get('lease_owner')!=token: return True
            uncertain=job.data.get('external_inflight',False)
            job.status='needs_review' if uncertain else 'failed' if job.attempts>=MAX_ATTEMPTS else 'queued'
            safe=str(e)[:300] if isinstance(e,(ContextUnavailable,RuntimeError)) else 'Processing failed; inspect local worker diagnostics without exposing credentials.'
            job.data=dict(job.data,error=safe)
            job.available_at=now()+timedelta(seconds=2**job.attempts)
            job.lease_until=None
            if kind=='parse' and job.status=='failed':
                doc=s.get(Source,job.data['source_id']); doc.data=dict(doc.data,state='failed',error=safe)
                case=s.get(Case,job.case_id)
                case.data=dict(case.data,state='needs_review')
    return True

async def main(once=False):
    if once: return await process_one()
    print('Delivery Memory worker: polling durable jobs',flush=True)
    while True:
        if not await process_one(): await asyncio.sleep(1)

if __name__=='__main__': asyncio.run(main('--once' in sys.argv))
