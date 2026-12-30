"""Application ContextStore contracts. Live operations validate discovered MCP schemas."""
import json
import os
from contextlib import asynccontextmanager
from typing import Protocol
from sqlalchemy import select
from .db import Session, FixtureMemory
from .config import CONTEXT_MODE

class ContextUnavailable(RuntimeError): pass

class ContextStore(Protocol):
    async def discover_capabilities(self) -> dict: ...
    async def search_approved_knowledge(self, workspace: str, query: str, session_id: str) -> list[dict]: ...
    async def save_candidate_learning(self, fact: dict, session_id: str) -> dict: ...
    async def publish_approved_learning(self, fact: dict, candidate_id: str, session_id: str) -> dict: ...
    async def record_agent_event(self, event: dict, session_id: str, role: str) -> dict: ...
    async def get_approved_learning(self, workspace: str, fact_id: str, session_id: str) -> dict | None: ...
    async def store_artifact_reference(self, event: dict, session_id: str) -> dict: ...
    async def inspect_integration_health(self) -> dict: ...

class FixtureContext:
    """Persistent offline test context. Deliberately not called Meko."""
    async def discover_capabilities(self): return dict(mode='fixture', tools=[], state='Fixture only')
    async def inspect_integration_health(self): return await self.discover_capabilities()
    async def search_approved_knowledge(self, workspace, query, session_id):
        with Session() as s:
            return [dict(row.data, context_origin='fixture', retrieval_session=session_id) for row in s.scalars(select(FixtureMemory).where(FixtureMemory.workspace_id == workspace))]
    async def save_candidate_learning(self, fact, session_id): return dict(id=f"fixture-candidate:{fact['fact_id']}", mode='fixture')
    async def publish_approved_learning(self, fact, candidate_id, session_id):
        key = f"fixture:{fact['fact_id']}:{fact['canonical_revision']}"
        with Session.begin() as s:
            s.merge(FixtureMemory(id=key, workspace_id=fact['workspace_id'], data=dict(fact, publication_id=key)))
        return dict(id=key, mode='fixture', shared=True)
    async def record_agent_event(self, event, session_id, role): return dict(mode='fixture', persisted='local-audit-only')
    async def get_approved_learning(self, workspace, fact_id, session_id):
        return next((f for f in await self.search_approved_knowledge(workspace, fact_id, session_id) if f['fact_id'] == fact_id), None)
    async def store_artifact_reference(self, event, session_id): return dict(mode='fixture', reference=event)

class UnavailableContext:
    async def discover_capabilities(self): return dict(mode='unavailable', state='Degraded', message='Shared memory is unavailable. Manual review remains available.')
    async def inspect_integration_health(self): return await self.discover_capabilities()
    async def search_approved_knowledge(self, *args): raise ContextUnavailable('Shared memory is unavailable; no fixture fallback.')

class MekoContext:
    def __init__(self):
        self.key = os.getenv('MEKO_API_KEY', '')
        self.datapack = os.getenv('MEKO_DATAPACK_ID', '')
        self.url = os.getenv('MEKO_MCP_URL', 'https://mcp.mekodata.ai/mcp')
        if self.url != 'https://mcp.mekodata.ai/mcp':
            raise ContextUnavailable('Only the verified Meko Cloud endpoint is supported.')
        if not self.key or not self.datapack: raise ContextUnavailable('Set MEKO_API_KEY and MEKO_DATAPACK_ID server-side.')

    @asynccontextmanager
    async def connection(self):
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client
        import httpx
        from datetime import timedelta
        try:
            async with streamablehttp_client(self.url, headers={'Authorization': f'Bearer {self.key}', 'User-Agent': 'delivery-memory/0.1 (MCP)'}, timeout=timedelta(seconds=25), httpx_client_factory=lambda **kw: httpx.AsyncClient(**kw, follow_redirects=False)) as (read, write, _):
                async with ClientSession(read, write) as session:
                    initialized = await session.initialize()
                    result = await session.list_tools()
                    schemas = {t.name: t.inputSchema for t in result.tools}
                    while result.nextCursor:
                        result = await session.list_tools(cursor=result.nextCursor)
                        schemas.update({t.name:t.inputSchema for t in result.tools})
                    self.server_version = initialized.serverInfo.version
                    yield session, schemas
        except ContextUnavailable: raise
        except Exception: raise ContextUnavailable('Meko request failed. Check credentials, grants, quotas and portal status; no fixture fallback.')

    async def discover_capabilities(self):
        async with self.connection() as (session, schemas):
            return dict(mode='live', state='Connected', endpoint=self.url, schemas=schemas, server_version=self.server_version,
                        cross_agent_verified=False, datapack_configured=True)

    async def call(self, session, schemas, name, arguments):
        from jsonschema import validate, ValidationError
        if name not in schemas: raise ContextUnavailable(f'Meko capability absent: {name}. No invented substitute.')
        # Scope always comes from server configuration, never from client/model input.
        if 'datapack_id' in schemas[name].get('properties', {}): arguments = dict(arguments, datapack_id=self.datapack)
        else: raise ContextUnavailable(f'{name} lacks an explicit datapack scope; refused.')
        try: validate(arguments, schemas[name])
        except ValidationError: raise ContextUnavailable(f'Current {name} schema differs from the documented contract. Inspect discovery output.')
        result = await session.call_tool(name, arguments)
        if result.isError: raise ContextUnavailable(f'Meko {name} returned an error.')
        payload = result.structuredContent
        if payload is None:
            chunks = [c.text for c in result.content if c.type == 'text']
            try: payload = json.loads('\n'.join(chunks))
            except Exception: raise ContextUnavailable(f'Meko {name} returned an unrecognized response.')
        if not isinstance(payload, dict) or payload.get('error') or payload.get('detail'):
            raise ContextUnavailable(f'Meko {name} returned an error-shaped response.')
        return payload

    async def conversation(self, session, schemas, session_id, role):
        out = await self.call(session, schemas, 'conversation_create', dict(agent_id=f'delivery-memory:{role}', session_id=session_id, title='Delivery Memory synthetic review'))
        identifier = out.get('conversation_id') or out.get('id')
        if not isinstance(identifier, str): raise ContextUnavailable('Conversation response lacks a verified identifier.')
        return identifier

    async def save_candidate_learning(self, fact, session_id):
        async with self.connection() as (session, schemas):
            conversation = await self.conversation(session, schemas, session_id, 'intake')
            result = await self.call(session, schemas, 'memory_add', dict(text='DELIVERY_MEMORY_FACT\n'+json.dumps(fact, sort_keys=True), conversation_id=conversation, agent_id='delivery-memory:intake', metadata={'fact_id':fact['fact_id'], 'canonical_revision':fact['canonical_revision']}))
            identifier = result.get('memory_id') or result.get('id')
            if not isinstance(identifier, str): raise ContextUnavailable('Memory response lacks a verified identifier; manual recovery required.')
            return dict(id=identifier, mode='live', conversation_id=conversation)

    async def publish_approved_learning(self, fact, candidate_id, session_id):
        async with self.connection() as (session, schemas):
            conversation = await self.conversation(session, schemas, session_id, 'intake')
            result = await self.call(session, schemas, 'memory_promote', dict(memory_ids=[candidate_id], conversation_id=conversation, agent_id='delivery-memory:intake'))
            # A generic success flag cannot prove collective visibility. Verify through knowledge search.
            receipt = {k:v for k,v in result.items() if k in ('id','memory_ids','knowledge_id','status','promoted_count') and isinstance(v,(str,int,bool,list))}
            return dict(id=candidate_id, mode='live', promotion_receipt=receipt, shared=False, verification_pending=True)

    async def search_approved_knowledge(self, workspace, query, session_id):
        async with self.connection() as (session, schemas):
            conversation = await self.conversation(session, schemas, session_id, 'reconciliation')
            result = await self.call(session, schemas, 'knowledgebase_search', dict(query=query, conversation_id=conversation, agent_id='delivery-memory:reconciliation', limit=8))
            hits = result.get('results')
            if not isinstance(hits, list): raise ContextUnavailable('Knowledge search response schema requires inspection; refused.')
            facts = []
            for hit in hits:
                text = hit.get('text') or hit.get('content') or ''
                if not isinstance(text, str) or 'DELIVERY_MEMORY_FACT\n' not in text: continue
                try:
                    decoded, _ = json.JSONDecoder().raw_decode(text.split('DELIVERY_MEMORY_FACT\n',1)[1].lstrip())
                    if decoded.get('workspace_id') == workspace:
                        facts.append(dict(decoded, context_origin='live', retrieval_session=session_id, retrieval_reference=hit.get('document_id')))
                except (ValueError, AttributeError): continue
            return facts

    async def record_agent_event(self, event, session_id, role):
        async with self.connection() as (session, schemas):
            conversation = await self.conversation(session, schemas, session_id, role)
            return await self.call(session, schemas, 'conversation_add_message', dict(conversation_id=conversation, agent_id=f'delivery-memory:{role}', input=json.dumps(event['input']), output=json.dumps(event['output']), seed=event['operation_id'], metadata={'summary':'Validated input/output facts only; private reasoning excluded.'}))
    async def get_approved_learning(self, workspace, fact_id, session_id):
        return next((f for f in await self.search_approved_knowledge(workspace, fact_id, session_id) if f.get('fact_id') == fact_id), None)
    async def store_artifact_reference(self, event, session_id):
        return await self.record_agent_event(dict(input={'artifact_reference':event}, output={'stored':'reference-only'}, operation_id=event['operation_id']), session_id, 'report')
    async def inspect_integration_health(self): return await self.discover_capabilities()

def get_context():
    if CONTEXT_MODE == 'fixture': return FixtureContext()
    if CONTEXT_MODE == 'unavailable': return UnavailableContext()
    return MekoContext()
