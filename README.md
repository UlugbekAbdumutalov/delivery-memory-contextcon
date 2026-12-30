# Delivery Memory

A working local operations desk for source-linked delivery quantity investigations. Review dispatch and receipt fields, reconcile exact quantities, govern reusable packaging facts, and approve immutable PDF/JSON review packets.

The dark interface puts the task first: **add documents → review quantities → export a packet**. Case cards show recorded sent/receipt values, and numbered Review / Compare / Export tabs guide the case workflow. Its original identity takes visual cues from ContextCon; see `docs/design.md`.

**Status: hosted synthetic-data MVP.** [Open the demo](https://delivery-memory-contextcon.vercel.app). Live Meko and model calls have not been verified. This is not yet a contest-complete or production-ready entry. See `PROJECT_STATUS.md` for evidence and blockers.

The hosted demo gives each visitor a separate workspace, available for 24 hours. It accepts only the supplied fictional sample files. Reviewer/approver switching demonstrates the workflow within that visitor's own sandbox; it is not production identity verification. Source bytes and reviewed state persist in PostgreSQL across server instances. Fixture jobs complete within bounded web requests. Expired sandboxes are refused immediately and their records are cleaned up when new sessions start.

![Operations desk](docs/screenshots/operations-desk.png)

## Start locally

Requires Node 24+, Python 3.12+, PostgreSQL 16+ and Chrome for browser tests. No GPU. All installations are project-local. The current workstation already has isolated dependencies and a running PostgreSQL cluster; the sibling `Start-Delivery-Memory.ps1` launcher uses that setup.

Windows PowerShell, clean checkout:

```powershell
.\scripts\setup.ps1 -Python 'C:\path\to\python.exe'
# Create an empty PostgreSQL database. Set DATABASE_URL in .env to it.
npm run db:migrate
npm run db:seed-demo
npm run doctor
npm run dev
```

POSIX shell:

```sh
sh scripts/setup.sh
# Create an empty PostgreSQL database. Set DATABASE_URL in .env to it.
npm run db:migrate
npm run db:seed-demo
npm run doctor
npm run dev
```

Open http://127.0.0.1:3000. Click **Open the review desk**. Local demo sessions deliberately offer reviewer/approver role switching; these are not production identities. The app refuses `DEMO_MODE=false` until production authentication is implemented. Keep it bound to loopback and use fictional records only.

The default database URL is `postgresql+psycopg://postgres@127.0.0.1:55437/delivery_memory`. Use your own isolated database, not an existing business database. The API does not silently create or migrate schemas on startup.

To use an existing isolated virtual environment, set `PYTHON_BIN` to its Python executable. Otherwise the commands select `.venv` automatically.

## Docker alternative

Copy `.env.example` to `.env`, set a random `SESSION_SECRET` (32+ characters), and add `POSTGRES_PASSWORD` with a random URL-safe password. Run `docker compose up --build`. Compose provisions PostgreSQL, migrations/demo seed, API, worker and web with persistent private volumes; only loopback ports are published. Docker is not installed on the current workstation, so this path has not been executed here. Stop the native database/web first to free ports 55437/3000.

## Try the four cases

1. **The first packaging question:** select Review evidence, confirm dispatch/receipt fields, then Compare quantities. Observe an unknown case/each relationship. The specification is a separate source. Propose factor `12`, supplier `S-01`, item `P-001`, packaging `V2`, valid `2026-01-01`–`2027-12-31`.
2. Switch to **Approver**, open Shared knowledge and confirm the source, exact scope, team visibility and promotion. The worker persists fixture context. Refresh until the actual status says **published · fixture**.
3. **Same item. A new session:** confirm fields and reconcile. Inspect the persistent fixture recall and underlying source. Restart services and reconcile again to see persistence; no process-global object supplies the fact.
4. **Another supplier, another pack:** confirm fields, reconcile, and observe rejection of supplier S-01's mapping for supplier S-02.
5. **A delivery in two parts:** review 20 dispatched versus 18 received. Import `fixtures/files/receipt-2.pdf`, confirm the second incremental event, and reconcile to zero difference. Re-upload the same bytes: no additional event is created.
6. In 3 Export, acknowledge unresolved facts when applicable and approve the exact revision. Download PDF and JSON from its immutable snapshot. Editing fields reopens the case; earlier snapshots stay unchanged.

## Commands

| Command                                                         | Behavior                                                                                    |
| --------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| `npm ci` + `python -m pip install -r apps/api/requirements.txt` | Install locked dependencies; setup scripts create `.venv` and `.env`                        |
| `npm run dev`                                                   | API :8000, durable worker and Next.js :3000                                                 |
| `npm run db:migrate`                                            | Alembic upgrade to head                                                                     |
| `npm run db:seed-demo`                                          | Idempotently create original fictional fixtures/cases                                       |
| `npm run demo:reset`                                            | Delete local fixture demo records and reseed; never deletes remote context                  |
| `npm run test:unit`                                             | Pure parser and deterministic rule tests                                                    |
| `npm run test:integration`                                      | Real PostgreSQL API/worker tests; isolated test cases                                       |
| `npm run test:e2e`                                              | Chrome workflows; **resets the local fixture demo dataset** first; services must be running |
| `npm run test:meko-live`                                        | Explicit opt-in live recall verification; blocked without configuration                     |
| `npm run meko:discover`                                         | Connect, discover current MCP schemas and save sanitized capability receipt                 |
| `npm run eval:stateless`                                        | Ten deterministic rule tasks without stored conversions                                     |
| `npm run eval:full-context`                                     | Same tasks with a fixture context bundle                                                    |
| `npm run eval:meko`                                             | Explicit blocker; live benchmark is not implemented or simulated                            |
| `npm run eval:compare`                                          | Record both fixture rule conditions; no model-performance claim                             |
| `npm run contracts`                                             | Export OpenAPI and generate TypeScript schemas                                              |
| `npm run build`                                                 | Production Next.js build and type check                                                     |
| `npm run doctor`                                                | Dependencies, database, safe configuration and credential/readiness distinctions            |
| `npm run worker`                                                | Run only the durable worker                                                                 |

Ordinary tests incur no provider charges. Test cases use `demo-south` with generated references and clean up their own data. Do not run integration tests concurrently with a live-credential deployment.

## Live context and agents

Set `CONTEXT_MODE=live`, server-side `MEKO_API_KEY` and a dedicated `MEKO_DATAPACK_ID`. First run discovery and inspect `docs/meko-discovered-schemas.json`; actual server schemas gate every adapter call. The adapter's documented response-shape assumptions remain unverified and fail closed when they differ. It must not be presented as a working live integration yet.

Create a new fictional candidate through the app, verify its source, approve promotion as an authorized maintainer/owner, then inspect the worker result. A publication is not marked shared until a different reconciliation session retrieves it through collective knowledge search. Uncertain remote write outcomes stop for inspection instead of repeating potentially non-idempotent writes.

For runtime model calls, set `AGENT_MODE=live`, `OPENAI_API_KEY`, an `OPENAI_MODEL` available to your account and a positive `LLM_RUN_TOKEN_BUDGET`. The budget caps output tokens per reconciliation; an input-character ceiling and no SDK retries bound individual requests. This is not a dollar ceiling or workspace-wide spending control. Live provider execution has not been tested or authorized for spending in this build.

`LIVE_SMOKE_ENABLED=true` and `LIVE_SMOKE_FACT_ID` opt into verifying an already human-approved, live-published fictional fact from fresh client sessions. It records observable facts only. Backend role labels under one account do not prove visibility for a different human member.

## Architecture and limitations

`apps/web`: Next.js/TypeScript operations interface. `apps/api`: FastAPI, Pydantic, exact-decimal rules and PostgreSQL registry. `delivery.worker` / `apps/worker`: PostgreSQL leases, bounded parsing subprocesses, publication outbox and sanitized agent-event persistence. `packages/contracts`: generated OpenAPI/TypeScript. `fixtures`: original fictional inputs. `evals`: measured fixture rule exercises. `docs` and `submission`: current design, setup and judging material.

Supported imports are deliberately narrow: one shipment/item per dispatch CSV; one digital DM-RECEIPT/1 PDF layout; DM-SPEC/1 supporting specifications; PNG/JPEG attachments without counts/OCR. Original PDFs use the browser's native viewer with an extracted-text/anchor alternative; PDF.js overlays and OCR are deferred. Redacted PDF/JSON derivatives remove exact selected strings from the packet data; they do not redact original source PDFs or images. The endpoint is documented in OpenAPI; the UI exposes original snapshot downloads.

No claims filing, carrier portals, ERP/inbox sync, payment, liability decision or customer validation is implemented. The local version stores private files on disk; the hosted fixture sandbox stores its small, known sample documents in PostgreSQL. Production identity, general-purpose private object storage, a retention UI and live model benchmarking remain pending. See `docs/deployment.md` and `docs/security-and-retention.md`.

Original code and fictional fixtures are MIT licensed. Third-party packages retain their licenses; see `THIRD_PARTY_LICENSES.md` and installed license files.
