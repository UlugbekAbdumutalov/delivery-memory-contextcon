"""Real-DB checks for the separate, anonymous fixture-only deployment mode."""
import copy
import asyncio
from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, delete
from delivery import config, worker
from delivery.api import app, limits
from delivery.db import Session, DemoSandbox, PrivateObject, Job, Audit, Snapshot, Fact, FixtureMemory, Source, Case, now, uid
from delivery.seed import fictional_documents

@pytest.fixture
def hosted(monkeypatch):
    ids=[]
    with monkeypatch.context() as m:
        m.setattr(config,'HOSTED_DEMO',True)
        m.setattr(config,'PUBLIC_ORIGIN','https://testserver')
        m.setattr(worker,'HOSTED_DEMO',True)
        for middleware in app.user_middleware:
            if middleware.cls.__name__=='SessionMiddleware': m.setitem(middleware.kwargs,'https_only',True)
        app.middleware_stack=None
        limits.clear()
        with TestClient(app,base_url='https://testserver') as a, TestClient(app,base_url='https://testserver') as b:
            for client in (a,b):
                response=client.post('/session',json={'role':'approver'})
                assert response.status_code==200,response.text
                assert '; secure' in response.headers['set-cookie'].lower()
                client.headers['x-csrf-token']=response.json()['csrf']
                assert response.json()['hosted_demo']
                ids.append(response.json()['user']['workspace_id'].split('guest-',1)[1].rsplit('-',1)[0])
            yield a,b
    app.middleware_stack=None
    with Session.begin() as s:
        for sid in ids:
            for model in (Job,Audit,Snapshot,Fact,FixtureMemory,Source,Case,PrivateObject):
                s.execute(delete(model).where(model.workspace_id.in_([f'guest-{sid}-north',f'guest-{sid}-south'])))
            s.execute(delete(DemoSandbox).where(DemoSandbox.id==sid))

def review(client,c):
    fields=copy.deepcopy(c['fields']);fields['fields_reviewed']=True
    for receipt in fields['receipts']: receipt['reviewed']=True
    r=client.put(f"/cases/{c['id']}/fields",json=dict(fields,revision=c['revision'],reason='Confirmed fictional sample fields'))
    assert r.status_code==200,r.text
    return r.json()

def test_visitors_sources_and_role_changes_are_isolated(hosted):
    a,b=hosted
    ca=a.get('/cases').json();cb=b.get('/cases').json()
    assert len(ca)==len(cb)==4 and {c['id'] for c in ca}.isdisjoint(c['id'] for c in cb)
    first=a.get('/cases/'+ca[0]['id']).json();source=first['sources'][0]
    assert b.get('/cases/'+first['id']).status_code==404
    assert b.get('/sources/'+source['id']+'/file').status_code==404
    assert a.get('/sources/'+source['id']+'/file').content
    old=a.get('/session').json()['user']['workspace_id']
    assert a.post('/session',json={'role':'reviewer','workspace':'demo-north'}).json()['user']['workspace_id']==old
    assert a.post('/session',json={'role':'reviewer','workspace':'demo-south'}).status_code==200
    assert a.get('/cases').json()==[]

def test_only_packaged_bytes_can_be_imported_and_jobs_finish(hosted):
    a,_=hosted
    c=next(c for c in a.get('/cases').json() if c['reference']=='DM-0004')
    path=f"/cases/{c['id']}"
    assert a.post(path+'/sources',files={'file':('real.pdf',b'customer document')}).status_code==422
    raw=fictional_documents()['receipt-2.pdf']
    r=a.post(path+'/sources',files={'file':('receipt-2.pdf',raw)})
    assert r.status_code==202,r.text
    c=a.get(path).json();assert len(c['fields']['receipts'])==2
    assert all(job['status']=='succeeded' for job in c['jobs'])
    c=review(a,c)
    r=a.post(path+'/reconcile',json={'revision':c['revision']});assert r.status_code==200,r.text
    c=r.json();assert c['result']['difference']=='0'
    r=a.post(path+'/approve',json={'revision':c['revision'],'acknowledge_unknowns':False});assert r.status_code==200,r.text
    snapshot=r.json()['snapshot_id']
    assert a.get('/snapshots/'+snapshot+'/export/pdf').content.startswith(b'%PDF')
    assert a.post(path+'/sources',files={'file':('renamed.pdf',raw)}).json()['duplicate']
    assert a.post(path+'/reconcile',json={'revision':c['revision']},headers={'origin':'https://evil.example'}).status_code==403

def test_expired_sandbox_refuses_existing_cookie(hosted):
    a,_=hosted
    workspace=a.get('/session').json()['user']['workspace_id']
    sid=workspace.split('guest-',1)[1].rsplit('-',1)[0]
    with Session.begin() as s: s.get(DemoSandbox,sid).expires_at=now()-timedelta(seconds=1)
    assert a.get('/cases').status_code==401
    assert a.get('/session').json()['user'] is None

def test_history_quota_bounds_writes_but_preserves_reads_and_logout(hosted):
    a,_=hosted
    workspace=a.get('/session').json()['user']['workspace_id']
    c=a.get('/cases').json()[0]
    with Session.begin() as s:
        for _ in range(250):
            s.add(Audit(workspace_id=workspace,case_id=c['id'],operation_id=uid(),data={'operation':'quota_test','summary':'Fictional hosted quota test'}))
    assert a.post('/cases/'+c['id']+'/reconcile',json={'revision':c['revision']}).status_code==429
    assert a.get('/cases').status_code==200
    assert a.delete('/session').status_code==200

def test_removed_lease_does_not_stop_the_worker(monkeypatch):
    monkeypatch.setattr(worker,'claim',lambda workspace=None:(uid(),uid()))
    assert asyncio.run(worker.process_one()) is True
