"""Anonymous judging sandboxes: isolated visitors, fixture-only, 24-hour expiry."""
from datetime import timedelta
from fastapi import HTTPException
from sqlalchemy import select, delete, func, text
from . import config
from .db import Session, DemoSandbox, PrivateObject, Job, Audit, Snapshot, Fact, FixtureMemory, Source, Case, uid, now
from .seed import seed_workspace

def cleanup_expired(s):
    expired=list(s.scalars(select(DemoSandbox).where(DemoSandbox.expires_at <= now()).with_for_update(skip_locked=True).limit(20)))
    for sandbox in expired:
        workspaces=[f'guest-{sandbox.id}-north', f'guest-{sandbox.id}-south']
        for model in (Job, Audit, Snapshot, Fact, FixtureMemory, Source, Case, PrivateObject):
            s.execute(delete(model).where(model.workspace_id.in_(workspaces)))
        s.delete(sandbox)

def begin(existing_id, zone):
    with Session.begin() as s:
        # Serialize allocation/cleanup so anonymous requests cannot exceed the cap.
        s.execute(text('SELECT pg_advisory_xact_lock(74163012)'))
        cleanup_expired(s)
        row=s.get(DemoSandbox,existing_id) if existing_id else None
        if row and row.expires_at <= now(): row=None
        if not row:
            if s.scalar(select(func.count()).select_from(DemoSandbox)) >= config.MAX_SANDBOXES:
                raise HTTPException(503,'The demo is at capacity. Please try again later.')
            row=DemoSandbox(id=uid(),expires_at=now()+timedelta(hours=24))
            s.add(row)
            seed_workspace(s,f'guest-{row.id}-north')
        return row.id, f'guest-{row.id}-{zone}'

def active(sandbox_id):
    with Session() as s:
        row=s.get(DemoSandbox,sandbox_id)
        return bool(row and row.expires_at > now())
