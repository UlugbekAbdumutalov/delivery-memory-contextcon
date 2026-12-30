"""Real PostgreSQL integration tests; isolated per-test fictional cases."""
import asyncio
import copy
import io
import json
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, delete, update
from delivery.api import app, limits
from delivery.db import Session, Case, Source, Fact, Snapshot, Audit, Job, FixtureMemory, now, uid
from delivery.seed import dispatch, receipt, scope_for, pdf_lines
from delivery.worker import process_one, claim
from delivery.context import FixtureContext, ContextUnavailable
from delivery import context as context_module
from delivery import service
from delivery.exports import pdf_packet, json_packet
from delivery.config import STORAGE

@pytest.fixture
def client():
    limits.clear()
    with TestClient(app) as c:
        r=c.post('/session',json={'role':'approver','workspace':'demo-south'})
        c.headers['x-csrf-token']=r.json()['csrf']
        yield c

@pytest.fixture
def case(client):
    scope=scope_for('TEST-'+uuid4().hex[:8])
    response=client.post('/cases',json={'title':'Automated fictional integration case','scope':scope,'authority':'operations_reviewer'})
    assert response.status_code==201,response.text
    value=response.json();case_id=value['id']
    yield value
    with Session.begin() as s:
        docs=list(s.scalars(select(Source).where(Source.case_id==case_id)))
        fact_ids=list(s.scalars(select(Fact.id).where(Fact.data['case_id'].as_string()==case_id)))
        for row in docs:
            path=STORAGE/row.storage_key
            if path.is_file(): path.unlink()
        for fact_id in fact_ids:
            s.execute(delete(FixtureMemory).where(FixtureMemory.data['fact_id'].as_string()==fact_id))
        for model in (Job,Audit,Snapshot,Source):s.execute(delete(model).where(model.case_id==case_id))
        for fact_id in fact_ids:s.execute(delete(Fact).where(Fact.id==fact_id))
        s.execute(delete(Case).where(Case.id==case_id))

def drain():
    for _ in range(30):
        if not asyncio.run(process_one()): break

def upload(client,case_id,name,raw):
    response=client.post(f'/cases/{case_id}/sources',files={'file':(name,raw)})
    assert response.status_code==202,response.text
    drain();return response.json()

def populated(client,case,quantity='60',unit='each',dispatched='5',dispatch_unit='case'):
    scope=case['fields']['scope'];cid=case['id']
    upload(client,cid,'dispatch.csv',dispatch(scope,dispatched,dispatch_unit))
    upload(client,cid,'receipt.pdf',receipt(scope,quantity,unit,'TEST-RECEIPT'))
    return client.get(f'/cases/{cid}').json()

def review(client,c):
    fields=copy.deepcopy(c['fields']);fields['fields_reviewed']=True
    for r in fields['receipts']:r['reviewed']=True
    result=client.put(f"/cases/{c['id']}/fields",json=dict(fields,revision=c['revision'],reason='Test reviewer confirmed source fields'))
    assert result.status_code==200,result.text
    return result.json()

def reconcile(client,c):
    result=client.post(f"/cases/{c['id']}/reconcile",json={'revision':c['revision']})
    assert result.status_code==200,result.text
    return result.json()

def candidate(client,c):
    result=upload(client,c['id'],'spec.pdf',pdf_lines('DM-SPEC/1',['Supplier S-01, item P-001, packaging V2','One case contains 12 eaches','Valid 2026-01-01 to 2027-12-31']))
    source_id=result['id'];c=client.get(f"/cases/{c['id']}").json()
    doc=next(d for d in c['sources'] if d['id']==source_id)
    scope=c['fields']['scope']
    body=dict(case_id=c['id'],supplier_id=scope['supplier_id'],item_id=scope['item_id'],packaging_version=scope['packaging_version'],from_unit='case',to_unit='each',factor='12',valid_from='2026-01-01',valid_until='2027-12-31',source_document_version=doc['version'],source_anchor=doc['anchors'][1]['anchor'],scope_description='Fictional supplier packaging specification, V2',supersedes=None)
    response=client.post('/facts',json=body)
    assert response.status_code==201,response.text
    return response.json(),c

def approve_fact(client,fact):
    response=client.post(f"/facts/{fact['fact_id']}/approve",json={'revision':fact['canonical_revision'],'share_confirmed':True})
    assert response.status_code==200,response.text
    drain()
    return next(f for f in client.get('/facts').json() if f['fact_id']==fact['fact_id'])

def test_session_csrf_and_role_enforcement(client,case):
    c=populated(client,case,quantity='5',unit='case');c=review(client,c);c=reconcile(client,c)
    old_token=client.headers.pop('x-csrf-token')
    r=client.post(f"/cases/{case['id']}/approve",json={'revision':c['revision'],'acknowledge_unknowns':True});assert r.status_code==403
    response=client.post('/session',json={'role':'reviewer','workspace':'demo-south'});client.headers['x-csrf-token']=response.json()['csrf']
    assert client.post(f"/cases/{case['id']}/approve",json={'revision':c['revision'],'acknowledge_unknowns':True}).status_code==403

def test_unreviewed_then_unknown_conversion(client,case):
    c=populated(client,case);c=reconcile(client,c)
    assert c['result']['difference'] is None and c['result']['status']=='insufficient_evidence'
    c=review(client,c);c=reconcile(client,c)
    assert 'unknown_unit_conversion' in {f['type'] for f in c['result']['findings']}
    assert c['result']['used_fact_ids']==[]

def test_approval_outbox_persistence_and_new_client_recall(client,case):
    c=populated(client,case);fact,c=candidate(client,c)
    assert fact['status']=='candidate'
    assert asyncio.run(FixtureContext().search_approved_knowledge('demo-south','',uid()))==[]
    fact=approve_fact(client,fact);assert fact['status']=='published' and fact['publication']['mode']=='fixture'
    # Genuine new adapter instance and session reads from persistent storage.
    recalled=asyncio.run(FixtureContext().get_approved_learning('demo-south',fact['fact_id'],uid()))
    assert recalled and recalled['canonical_revision']==fact['canonical_revision']
    c=review(client,client.get(f"/cases/{case['id']}").json());c=reconcile(client,c)
    assert c['result']['difference']=='0' and c['result']['memories'][0]['context_origin']=='fixture'
    assert c['result']['used_fact_ids']==[fact['fact_id']]

def test_reject_other_supplier_and_stale_canonical(client,case):
    c=populated(client,case);f,c=candidate(client,c);f=approve_fact(client,f)
    c=review(client,client.get(f"/cases/{case['id']}").json())
    fields=copy.deepcopy(c['fields']);fields['scope']['supplier_id']='S-02'
    c=client.put(f"/cases/{c['id']}/fields",json=dict(fields,revision=c['revision'],reason='Different supplier')).json()
    c=reconcile(client,c);assert c['result']['difference'] is None
    assert any(x['reason']=='supplier_id mismatch' for x in c['result']['rejected_memories'])
    with Session.begin() as s:
        row=s.get(Fact,f['fact_id']);row.status='superseded';row.revision+=1
    c=reconcile(client,c)
    assert any('stale' in x['reason'] for x in c['result']['rejected_memories'])

def test_duplicate_bytes_and_distinct_incremental_receipts(client,case):
    c=populated(client,case,quantity='18',unit='carton',dispatched='20',dispatch_unit='carton')
    raw=receipt(case['fields']['scope'],'2','carton','SECOND')
    first=upload(client,case['id'],'second.pdf',raw);c=review(client,client.get(f"/cases/{case['id']}").json());c=reconcile(client,c)
    assert c['result']['difference']=='0'
    revision=c['revision'];duplicate=upload(client,case['id'],'renamed.pdf',raw)
    after=client.get(f"/cases/{case['id']}").json()
    assert duplicate['duplicate'] and duplicate['id']==first['id']
    assert len(after['fields']['receipts'])==2 and after['revision']==revision

def test_same_event_different_file_requires_review(client,case):
    c=populated(client,case)
    raw=receipt(case['fields']['scope'],'59','each','TEST-RECEIPT')
    upload(client,c['id'],'revision.pdf',raw)
    c=client.get(f"/cases/{c['id']}").json()
    assert len(c['fields']['receipts'])==1 and any(d.get('warning') for d in c['sources'])
    assert c['fields']['fields_reviewed'] is False

def test_stale_edits_rejected_and_original_extract_preserved(client,case):
    c=populated(client,case);old_revision=c['revision'];c=review(client,c)
    result=client.put(f"/cases/{case['id']}/fields",json=dict(c['fields'],revision=old_revision,reason='Stale edit attempt'))
    assert result.status_code==409
    receipt_doc=next(x for x in c['sources'] if x['kind']=='receipt')
    assert receipt_doc['fields']['reviewed'] is False and c['fields']['receipts'][0]['reviewed'] is True

def test_immutable_packet_pdf_json_and_reopen(client,case):
    c=populated(client,case,quantity='5',unit='case');c=review(client,c);c=reconcile(client,c)
    response=client.post(f"/cases/{c['id']}/approve",json={'revision':c['revision'],'acknowledge_unknowns':True})
    assert response.status_code==200,response.text
    sid=response.json()['snapshot_id']
    exported=client.get(f'/snapshots/{sid}/export/json').json()
    pdf=client.get(f'/snapshots/{sid}/export/pdf')
    assert pdf.content.startswith(b'%PDF')
    from pypdf import PdfReader
    text='\n'.join(p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages)
    assert c['reference'] in text and 'No liability' not in text
    fields=copy.deepcopy(c['fields']);fields['dispatched']='6'
    updated=client.put(f"/cases/{c['id']}/fields",json=dict(fields,revision=c['revision'],reason='New reviewed dispatch quantity')).json()
    assert updated['approval'] is None and updated['state']=='reopened'
    assert client.get(f'/snapshots/{sid}/export/json').json()==exported
    with pytest.raises(Exception):
        with Session.begin() as s: s.execute(update(Snapshot).where(Snapshot.id==sid).values(data={'changed':True}))

def test_unknowns_need_explicit_acknowledgement(client,case):
    c=review(client,populated(client,case));c=reconcile(client,c)
    assert client.post(f"/cases/{c['id']}/approve",json={'revision':c['revision'],'acknowledge_unknowns':False}).status_code==422
    assert client.post(f"/cases/{c['id']}/approve",json={'revision':c['revision'],'acknowledge_unknowns':True}).status_code==200

def test_workspace_isolation_all_resources(client,case):
    c=populated(client,case,quantity='5',unit='case');c=review(client,c);c=reconcile(client,c)
    sid=client.post(f"/cases/{c['id']}/approve",json={'revision':c['revision'],'acknowledge_unknowns':True}).json()['snapshot_id']
    response=client.post('/session',json={'role':'approver','workspace':'demo-north'});client.headers['x-csrf-token']=response.json()['csrf']
    for path in (f"/cases/{c['id']}",f"/cases/{c['id']}/activity",f"/sources/{c['sources'][0]['id']}/file",f'/snapshots/{sid}',f'/snapshots/{sid}/export/pdf'):
        assert client.get(path).status_code==404,path

def test_unavailable_context_never_falls_back(client,case,monkeypatch):
    c=review(client,populated(client,case));monkeypatch.setattr(service,'get_context',lambda:context_module.UnavailableContext())
    c=reconcile(client,c)
    assert c['result']['context_state']=='Degraded' and c['result']['difference'] is None and c['result']['memories']==[]

def test_candidate_is_not_shared_without_human_approval(client,case):
    c=populated(client,case);f,c=candidate(client,c)
    response=client.post(f"/facts/{f['fact_id']}/approve",json={'revision':1,'share_confirmed':False})
    assert response.status_code==422
    assert asyncio.run(FixtureContext().get_approved_learning('demo-south',f['fact_id'],uid())) is None

def test_parse_resume_does_not_repeat_receipt_events(client,case):
    c=populated(client,case)
    with Session.begin() as s:
        job=s.scalar(select(Job).where(Job.case_id==c['id'],Job.kind=='parse'))
        job.status='queued';job.available_at=now();job.attempts=0
    drain();after=client.get(f"/cases/{c['id']}").json()
    assert len(after['fields']['receipts'])==1

def test_uncertain_external_write_not_retried(client,case):
    with Session.begin() as s:
        j=Job(workspace_id='demo-south',case_id=case['id'],operation_id=uid(),kind='publish',status='queued',data={'external_inflight':True});s.add(j);s.flush();jid=j.id
    claim()
    with Session() as s:
        j=s.get(Job,jid);assert j.status=='needs_review' and j.attempts==0

def test_expired_lease_fences_stale_worker_checkpoint(client,case):
    from datetime import timedelta
    from delivery.worker import checkpoint,LEASE_OWNER,LeaseLost
    with Session.begin() as s:
        job=Job(workspace_id='demo-south',case_id=case['id'],operation_id=uid(),kind='agent_event',status='running',lease_until=now()-timedelta(seconds=1),data={'lease_owner':'old-worker'})
        s.add(job);s.flush();jid=job.id
    claimed=claim();assert claimed and claimed[0]==jid
    LEASE_OWNER.set('old-worker')
    with pytest.raises(LeaseLost):checkpoint(jid,stage='incorrect-stale-write')
    with Session() as s:assert 'stage' not in s.get(Job,jid).data

def test_invalid_and_cross_origin_uploads(client,case):
    assert client.post(f"/cases/{case['id']}/sources",files={'file':('x.pdf',b'<html>fake</html>')}).status_code==422
    assert client.post('/cases',json={},headers={'Origin':'https://untrusted.example'}).status_code==403

def test_sensitive_string_absent_from_redacted_json_and_pdf(client,case):
    c=populated(client,case,quantity='5',unit='case');c=review(client,c);c=reconcile(client,c)
    sid=client.post(f"/cases/{c['id']}/approve",json={'revision':c['revision'],'acknowledge_unknowns':True}).json()['snapshot_id']
    sensitive=c['fields']['scope']['shipment_ref']
    derivative=client.post(f'/snapshots/{sid}/redacted-export/json',json={'terms':[sensitive]})
    assert derivative.status_code==200 and sensitive not in derivative.text
    pdf=client.post(f'/snapshots/{sid}/redacted-export/pdf',json={'terms':[sensitive]})
    from pypdf import PdfReader
    extracted='\n'.join(p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages)
    assert sensitive not in extracted and '[REDACTED]' in extracted
    assert sensitive in client.get(f'/snapshots/{sid}/export/json').text
