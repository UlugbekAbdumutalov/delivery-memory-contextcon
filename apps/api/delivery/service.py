import copy
import json
from sqlalchemy import select, update
from fastapi import HTTPException
from .db import Case, Source, Fact, Snapshot, Job, Audit, audit, stamp, uid, now
from .engine import reconcile
from .context import get_context, ContextUnavailable
from .agents import AgentRunner

def case_for(s, case_id, workspace):
    row = s.scalar(select(Case).where(Case.id == case_id, Case.workspace_id == workspace))
    if not row: raise HTTPException(404, 'Case not found')
    return row

def sources_for(s, case):
    return list(s.scalars(select(Source).where(Source.case_id == case.id, Source.workspace_id == case.workspace_id).order_by(Source.created_at)))

def source_json(row, include_text=True):
    data = dict(row.data)
    if not include_text: data.pop('text', None)
    return dict(data, id=row.id, version=f'{row.id}:1', filename=row.filename, mime=row.mime, digest=row.digest, created_at=row.created_at.isoformat())

def fact_json(row):
    return dict(row.data, fact_id=row.id, workspace_id=row.workspace_id, canonical_revision=row.revision, status=row.status)

def case_json(s, case):
    return dict(case.data, id=case.id, workspace_id=case.workspace_id, revision=case.revision,
                updated_at=case.updated_at.isoformat(), sources=[source_json(x) for x in sources_for(s,case)],
                snapshots=[dict(id=x.id, revision=x.revision, created_at=x.created_at.isoformat()) for x in s.scalars(select(Snapshot).where(Snapshot.case_id==case.id, Snapshot.workspace_id==case.workspace_id).order_by(Snapshot.created_at.desc()))],
                jobs=[dict(id=j.id, kind=j.kind, status=j.status, attempts=j.attempts, message=j.data.get('error')) for j in s.scalars(select(Job).where(Job.case_id==case.id, Job.workspace_id==case.workspace_id))])

def revise(s, case, expected, data):
    result = s.execute(update(Case).where(Case.id==case.id, Case.revision==expected).values(data=data, revision=expected+1, updated_at=now()).execution_options(synchronize_session=False))
    if result.rowcount != 1: raise HTTPException(409, 'Case changed. Reload the latest revision before editing.')
    s.expire(case); s.refresh(case)

def enqueue(s, workspace, case_id, kind, operation, data):
    existing = s.scalar(select(Job).where(Job.operation_id==operation))
    if existing: return existing
    job = Job(workspace_id=workspace, case_id=case_id, kind=kind, operation_id=operation, data=data)
    s.add(job)
    return job

def ensure_source_links(s, case, fields):
    ids = {x.id for x in sources_for(s,case) if x.data.get('state') == 'succeeded'}
    referenced = {fields['dispatch_source_id']} | {r['source_id'] for r in fields['receipts']}
    if not referenced <= ids: raise HTTPException(422, 'Every reviewed quantity must cite a processed source in this case.')
    events = [r['event_id'] for r in fields['receipts']]
    if len(events) != len(set(events)): raise HTTPException(422, 'Duplicate receipt event IDs require review; do not add them twice.')

async def run_reconciliation(s, case, role_session):
    docs = sources_for(s,case)
    source_versions = {f'{x.id}:1' for x in s.scalars(select(Source).where(Source.workspace_id==case.workspace_id))}
    canonical = {x.id:x for x in s.scalars(select(Fact).where(Fact.workspace_id==case.workspace_id))}
    context_state = 'Fixture only'; candidates=[]; rejected=[]
    try:
        store = get_context()
        retrieved = await store.search_approved_knowledge(case.workspace_id, 'DELIVERY_MEMORY_FACT '+json.dumps(case.data['fields']['scope']), role_session)
        context_state = 'Connected' if any(x.get('context_origin')=='live' for x in retrieved) else 'Fixture only' if store.__class__.__name__=='FixtureContext' else 'Connected'
        for fact in retrieved:
            current = canonical.get(fact.get('fact_id'))
            if not current or current.status not in ('published','approved_local') or current.revision != fact.get('canonical_revision'):
                rejected.append(dict(fact_id=fact.get('fact_id','unknown'), reason='canonical approval or revision is stale')); continue
            current_json = fact_json(current)
            keys = ('supplier_id','item_id','packaging_version','factor','from_unit','to_unit','valid_from','valid_until','source_document_version','approval_id')
            if any(fact.get(k) != current_json.get(k) for k in keys):
                rejected.append(dict(fact_id=current.id, reason='retrieved value differs from canonical registry')); continue
            if not any(x['fact_id']==current.id for x in candidates): candidates.append(dict(current_json, context_origin=fact.get('context_origin'), retrieval_session=role_session, retrieval_reference=fact.get('retrieval_reference')))
    except ContextUnavailable:
        context_state = 'Degraded'
    # Locally approved facts are a deliberate manual path, not a claim of remote retrieval.
    for row in canonical.values():
        if row.status == 'approved_local' and not row.data.get('publication'):
            candidates.append(dict(fact_json(row), context_origin='approved-local'))
    result = reconcile(case.data['fields'], candidates, case.workspace_id, source_versions)
    result['rejected_memories'] += rejected
    result['context_state'] = context_state
    result['memories'] = [f for f in candidates if f['fact_id'] in result['used_fact_ids']]
    result['session_id'] = role_session
    result['source_revision'] = case.revision
    runner = AgentRunner(); agent_outputs=[]
    for role in ('intake','reconciliation','report'):
        payload = dict(scope=case.data['fields']['scope'], result=result if role!='intake' else {'sources':[dict(source_id=d.id, extracted_fields=d.data.get('fields',{}), tokens=d.data.get('anchors',[])[:20]) for d in docs]}, unresolved=result['unresolved'])
        try:
            output, usage = await runner.run(role, payload, [x.id for x in docs], result['used_fact_ids'], result['finding_ids'])
            agent_outputs.append(dict(role=role, output=output, usage=usage, status='succeeded'))
        except Exception:
            # Never persist provider exception text, which can contain request headers or secrets.
            agent_outputs.append(dict(role=role, status='unavailable', output=None, usage=None))
    result['agents'] = agent_outputs
    data = copy.deepcopy(case.data)
    data.update(result=result, state='ready_for_approval', approval=None)
    revise(s,case,case.revision,data)
    for agent in agent_outputs:
        operation_id = f"{role_session}:{agent['role']}"
        audit(s,case.workspace_id,case.id,'agent_stage',agent['role'],'Validated role output recorded.' if agent['status']=='succeeded' else 'Provider unavailable; deterministic review remains available.',
              operation_id=operation_id, session_id=role_session, revision=case.revision, source_ids=[x.id for x in docs], fact_ids=result['used_fact_ids'], status=agent['status'], usage=agent['usage'], output=agent['output'])
        if agent['status']=='succeeded':
            enqueue(s,case.workspace_id,case.id,'agent_event',f'memory-event:{operation_id}',dict(event={'input':{'case_id':case.id,'revision':case.revision,'source_ids':[d.id for d in docs],'fact_ids':result['used_fact_ids']},'output':agent['output'],'operation_id':operation_id},session_id=role_session,role=agent['role']))
    return result

def approve_packet(s, case, expected, actor, acknowledge):
    if case.revision != expected: raise HTTPException(409,'Stale revision')
    result = case.data.get('result')
    if not result or case.data.get('state') != 'ready_for_approval': raise HTTPException(422,'Run reconciliation for the current reviewed revision first.')
    if not case.data['fields']['fields_reviewed'] or any(not r['reviewed'] for r in case.data['fields']['receipts']):
        raise HTTPException(422,'Review all linked fields before approving a packet.')
    if result['unresolved'] and not acknowledge: raise HTTPException(422,'Explicitly acknowledge unresolved facts before approving this revision.')
    # Canonical approvals may have changed since the last engine run.
    for used in result['memories']:
        current = s.get(Fact,used['fact_id'])
        if not current or current.status not in ('approved_local','published') or current.revision != used['canonical_revision']:
            raise HTTPException(409,'A used memory changed. Re-run reconciliation.')
    snapshot_id=uid()
    snapshot = dict(case_id=case.id, case_reference=case.data['reference'], title=case.data['title'], revision=case.revision,
        prepared_at=stamp(), purpose='Neutral review of recorded delivery quantities; no liability or entitlement determination.',
        fields=copy.deepcopy(case.data['fields']), result=copy.deepcopy(result),
        documents=[source_json(x) for x in sources_for(s,case)],
        human_decision=dict(approved_by=actor, approved_at=stamp(), acknowledged_unknowns=acknowledge),
        versions=dict(application='0.1.0', rule=result['rule_version'], parser='DM-RECEIPT/1 + dispatch/1'),
        snapshot_id=snapshot_id)
    s.add(Snapshot(id=snapshot_id,workspace_id=case.workspace_id,case_id=case.id,revision=case.revision,data=snapshot))
    data=copy.deepcopy(case.data); data.update(state='approved',approval={'snapshot_id':snapshot_id,'revision':case.revision,'approved_by':actor})
    # Approval attaches to the existing revision; guarded atomic update prevents racing edits.
    result_update=s.execute(update(Case).where(Case.id==case.id,Case.revision==expected).values(data=data).execution_options(synchronize_session=False))
    if result_update.rowcount!=1: raise HTTPException(409,'Concurrent edit invalidated approval')
    audit(s,case.workspace_id,case.id,'packet_approved',actor,'Approved immutable evidence snapshot.',revision=case.revision,snapshot_id=snapshot_id)
    return snapshot_id
