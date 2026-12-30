"""Hosted fixture bytes live in Postgres, never an instance's ephemeral disk."""
from . import config
from .db import PrivateObject

def put(session, key, workspace, content):
    if config.HOSTED_DEMO:
        session.add(PrivateObject(id=key, workspace_id=workspace, content=content))
    else:
        config.STORAGE.mkdir(parents=True, exist_ok=True)
        (config.STORAGE / key).write_bytes(content)

def get(session, key, workspace):
    if config.HOSTED_DEMO:
        row = session.get(PrivateObject, key)
        if not row or row.workspace_id != workspace:
            raise FileNotFoundError('Source bytes unavailable')
        return row.content
    return (config.STORAGE / key).read_bytes()
