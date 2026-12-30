# Architecture and current boundaries

The Next.js client sends same-origin requests through a rewrite to FastAPI. Starlette signed sessions establish a local demo identity and server-selected workspace. All API object lookups check that workspace. The API and worker share PostgreSQL and private generated object keys.

```mermaid
flowchart LR
  Reviewer --> Web[Next.js operations desk]
  Web --> API[FastAPI authorization and review]
  API --> PG[(PostgreSQL canonical registry)]
  API --> Objects[Private original files]
  PG --> Worker[Leased worker]
  Worker --> Parser[Bounded extraction subprocess]
  Worker --> Context[ContextStore adapter]
  Context --> Fixture[(Persistent fixture context)]
  Context -. configured live mode .-> Meko[Meko Cloud MCP]
  API --> Rules[Exact deterministic rules]
  API --> Agents[Three bounded role prompts]
  Agents -. configured live mode .-> Model[Structured-output provider]
  API --> Snapshot[Immutable approved snapshot]
  Snapshot --> Export[PDF and JSON derivatives]
```

Domain tables are cases, immutable original sources, canonical versioned facts, snapshots, audit events, jobs and a deliberately separate fixture context table. Case fields use validated JSON snapshots with decimal strings; relational columns support tenant isolation and revision checks. Alembic records schema version 0001; a database trigger prevents snapshot updates. Exports do not read mutable case fields.

Intake parsing is deterministic. A configured Intake model receives candidate source tokens; Reconciliation and Report receive the deterministic result. All structured outputs are schema-checked and their citations are checked against real IDs. Human review remains authoritative. Model prose is supplementary and cannot establish a conversion or overwrite the engine's result.

PostgreSQL jobs use `FOR UPDATE SKIP LOCKED`, 90-second leases, three bounded attempts and delayed retries. Parsing runs in a subprocess with a 25-second timeout; byte/page/pixel bounds apply. Imported duplicate bytes return the existing source. Duplicate event IDs across distinct bytes are surfaced as warnings and not appended automatically.

Human fact approval and publication enqueue happen in one transaction. Publication checkpoints candidate ID, promotion and collective-recall stages. Non-idempotent external writes interrupted after dispatch are held for manual recovery; the system does not promise exactly-once remote delivery. Retry of a pending collective search does not repeat promotion.

The sequential role run currently executes inside the reconciliation request, protected by a final revision compare-and-swap. Durable role-stage resume across provider calls is deferred; durable document/publication jobs are implemented. Snapshot replay is deterministic engine reconstruction from saved reviewed inputs. Re-running a model is a new execution.
