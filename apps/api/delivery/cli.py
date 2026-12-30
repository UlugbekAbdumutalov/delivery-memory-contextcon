import asyncio
import importlib.metadata
import json
import os
import sys
from pathlib import Path
from sqlalchemy import select
from .config import ROOT, CONTEXT_MODE, AGENT_MODE, validate_startup
from .db import Session, Fact, uid, stamp
from .context import get_context, ContextUnavailable

def doctor():
    checks={}
    try: validate_startup(); checks['configuration']='ok'
    except RuntimeError as e: checks['configuration']=str(e)
    try:
        with Session() as s: s.execute(select(1))
        checks['database']='connected'
    except Exception: checks['database']='unavailable: check DATABASE_URL and PostgreSQL; credentials redacted'
    for pkg in ('fastapi','pypdf','mcp','openai','sqlalchemy'):
        try: checks[pkg]=importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError: checks[pkg]='missing dependency'
    checks.update(context_mode=CONTEXT_MODE,agent_mode=AGENT_MODE,
        meko_credentials='configured, untested' if os.getenv('MEKO_API_KEY') and os.getenv('MEKO_DATAPACK_ID') else 'missing',
        model_credentials='configured, untested' if os.getenv('OPENAI_API_KEY') and os.getenv('OPENAI_MODEL') else 'missing',
        live_readiness='not verified; run explicit discovery and smoke test',demo_only=True)
    print(json.dumps(checks,indent=2))
    return 0 if checks.get('configuration')=='ok' and checks.get('database')=='connected' else 1

async def meko_discover():
    if CONTEXT_MODE!='live': raise ContextUnavailable('Discovery requires CONTEXT_MODE=live and dedicated demo datapack credentials. No live result produced.')
    output=await get_context().discover_capabilities()
    path=ROOT/'docs'/'meko-discovered-schemas.json'
    path.write_text(json.dumps(dict(verified_at=stamp(),**output),indent=2),encoding='utf-8')
    print(f'Discovered {len(output["schemas"])} tool schemas. Saved sanitized schema receipt to {path.name}.')

async def meko_smoke():
    if CONTEXT_MODE!='live' or os.getenv('LIVE_SMOKE_ENABLED')!='true': raise ContextUnavailable('Live smoke disabled. Set live mode, dedicated demo credentials and LIVE_SMOKE_ENABLED=true after human approval.')
    fact_id=os.getenv('LIVE_SMOKE_FACT_ID','')
    with Session() as s:
        row=s.get(Fact,fact_id)
        if not row or row.status!='published' or row.data.get('publication',{}).get('mode')!='live':
            raise ContextUnavailable('Create, human-approve and publish one fictional fact through the app first; set LIVE_SMOKE_FACT_ID to its ID.')
        workspace=row.workspace_id; revision=row.revision
    store=get_context(); await store.discover_capabilities()
    first=await store.get_approved_learning(workspace,fact_id,f'smoke-session:{uid()}')
    # A fresh client/session represents backend restart, not another human identity.
    second=await get_context().get_approved_learning(workspace,fact_id,f'after-restart:{uid()}')
    if not first or not second or second.get('canonical_revision')!=revision: raise ContextUnavailable('Live recall was not confirmed; no success receipt written.')
    result=dict(verified_at=stamp(),mode='live',fact_id=fact_id,canonical_revision=revision,
        verified=True,new_client_session=True,identity_model='Distinct role/session labels under one backend Meko identity; not a multi-member sharing test.',
        provider_internal_tokens='unavailable',private_reasoning='not collected')
    (ROOT/'docs'/'meko-live-smoke.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))

def evaluate(condition):
    from .engine import reconcile
    from .benchmark import tasks
    if condition=='meko': raise ContextUnavailable('No live Meko/model benchmark has been run. Configure and verify live integration before producing condition C results.')
    conditions=['stateless','full-context'] if condition=='compare' else [condition]
    if not set(conditions)<={'stateless','full-context'}: raise ValueError('Unknown evaluation condition')
    results=[]
    import time
    for name in conditions:
        rows=[]
        for task in tasks():
            start=time.perf_counter()
            result=reconcile(task['fields'],task['facts'] if name=='full-context' else [],'eval-workspace',{'spec:1'})
            actual=result['difference'] if result['status']=='resolved' else 'unresolved'
            rows.append(dict(sequence=task['sequence'],actual=actual,expected=task['truth'],correct=actual==task['truth'],elapsed_ms=round((time.perf_counter()-start)*1000,4)))
        result=dict(condition=name,execution='deterministic fixture rule exercise; no LLM calls',count=len(rows),correct=sum(r['correct'] for r in rows),rows=rows,
            measured_at=stamp(),application_llm_tokens=0,mcp_calls=0,total_system_tokens='not measured',cost='not measured',model_benchmark=False)
        (ROOT/'evals'/f'{name}-fixture-results.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        results.append({k:v for k,v in result.items() if k!='rows'})
    print(json.dumps(results,indent=2))

def main():
    command=sys.argv[1] if len(sys.argv)>1 else 'doctor'
    try:
        if command=='doctor': return doctor()
        if command in ('seed','reset'):
            if command=='reset' and CONTEXT_MODE!='fixture':
                raise ValueError('Demo reset is allowed only in fixture context mode. Live shared memory is never bulk-deleted.')
            from .seed import seed
            seed(reset=command=='reset')
        elif command=='contracts':
            from .api import app
            (ROOT/'packages'/'contracts'/'openapi.json').write_text(json.dumps(app.openapi(),indent=2),encoding='utf-8')
        elif command=='meko-discover':
            if CONTEXT_MODE!='live': raise ContextUnavailable('Discovery requires live mode and dedicated demo credentials. No live result produced.')
            asyncio.run(meko_discover())
        elif command=='meko-smoke':
            if CONTEXT_MODE!='live' or os.getenv('LIVE_SMOKE_ENABLED')!='true':
                raise ContextUnavailable('Live smoke disabled. Configure dedicated demo credentials and opt in explicitly. No live call or success receipt produced.')
            asyncio.run(meko_smoke())
        elif command=='eval': evaluate(sys.argv[2] if len(sys.argv)>2 else 'compare')
        else: raise ValueError(f'Unknown command: {command}')
        return 0
    except (ContextUnavailable,ValueError) as e:
        print(json.dumps(dict(status='blocked',message=str(e)),indent=2)); return 2

if __name__=='__main__': sys.exit(main())
