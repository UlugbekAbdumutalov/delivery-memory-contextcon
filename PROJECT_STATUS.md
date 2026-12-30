# Project status — 30 December 2026

**Working local synthetic-data MVP; live contest integration is still pending.**

The interface now uses an original dark identity informed by the rendered ContextCon themes page: near-black surfaces, violet controls, mint labels, self-hosted Inter/Space Grotesk, a bespoke evidence-map SVG and numbered investigation cards with a table-view option. The review workflow, fixture labels and approval gates remain intact. See `docs/design.md`.

The final layout puts the operational goal ahead of branding: a direct delivery-quantity question, a short Add documents / Review quantities / Export packet guide, and source-backed sent/receipt previews on each case. Large metric panels and the repeated desk illustration were removed. The case's primary action guides field review before comparison, with consistent outcome labels and numbered Review / Compare / Export tabs.

Repository: https://github.com/UlugbekAbdumutalov/delivery-memory-contextcon — verified owner `UlugbekAbdumutalov`, **private**. Direct user approval to create and synchronize this repository was received in chat. The earlier delivery-evidence repository was not changed. Full MVP commit `6ac240f64b7753479d9e0f9335fbca01fa0b1677` was synchronized through the authenticated GitHub connector, its tree matched all reviewed local files, and the identical Git objects were imported into the local checkout. This handoff-status update follows that verified implementation commit; use `git rev-parse HEAD` or GitHub main for the final head. CLI Git credentials remain unconfigured; future connector synchronization can continue without exposing a token.

## Implemented and exercised

- Next.js/TypeScript operations desk, case list/search, import dialog, source review, explicit field/link confirmation and correction, reconciliation, shared knowledge, activity, packet approval/export, demo scenarios and settings.
- FastAPI with typed contracts; PostgreSQL migrations, persistent private objects, revision checks, canonical facts, immutable approved snapshots and observable audit events.
- Supported one-line dispatch CSV and DM-RECEIPT/1 digital PDF parsing with source anchors. PNG/JPEG attachments carry no inferred counts. Unsupported layouts are refused.
- Exact-decimal reconciliation, unknown prerequisites, scoped/date-bound conversions, rejected subsets, returns, split receipts, duplicate bytes/events, stale/superseded/conflicting knowledge checks.
- Human fact approval with explicit sharing confirmation and transactional publication outbox. Persistent fixture context is read by fresh sessions; it is never described as Meko.
- PostgreSQL leases, bounded retries, extraction subprocess timeout, stage checkpoints, stale-worker fencing and manual recovery for uncertain external writes.
- Reviewer/approver gates, per-session mutation token, workspace isolation, origin/type/size/page/pixel/job limits and safe filenames.
- Source-linked immutable PDF/JSON packet export and exact-string redacted derivatives. A test extracts generated PDF text to prove selected strings were removed.
- Three bounded runtime role prompts, structured-output/citation validation and explicit fixture/live/unavailable modes. Live calls are configured but unverified; ordinary tests use no providers.
- Reproducible original fictional fixtures, native setup scripts, Docker Compose definitions, generated OpenAPI/TypeScript, licenses, submission drafts and an explicit limitation record.

## Checks actually completed

| Check                                    | Observed result                                                                                             |
| ---------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `npm run test:unit`                      | 54 passed                                                                                                   |
| `npm test`                               | 71 passed, including 17 real PostgreSQL integration tests                                                   |
| `npm run test:e2e`                       | 3 Chrome workflows passed from a fresh fixture reset                                                        |
| `npm run build`                          | Production build and TypeScript passed                                                                      |
| `npm run contracts`                      | Generated OpenAPI and TypeScript schemas                                                                    |
| Actual backend process restart           | Fresh fixture recall confirmed with zero difference; sanitized receipt in `docs/fixture-restart-check.json` |
| `npm run doctor`                         | Dependencies/configuration valid; database connected; Meko/model credentials missing                        |
| `npm run eval:compare`                   | Ten deterministic controls: stateless 6/10; approved fixture bundle 10/10                                   |
| Live discovery/smoke/evaluation commands | Correct explicit blocker, no live call or fabricated success                                                |

The fixture scores are intentionally constructed rule checks, **not** model accuracy, live Meko performance, measured savings or customer outcomes. No total-system token or cost result is claimed. TestClient emits a compatibility deprecation warning recommending httpx2; current tests pass with the pinned httpx version.

## Remaining blockers and boundaries

1. Configure a dedicated Meko demo datapack/key privately in `.env`; discover actual server schemas, adapt unverified response assumptions and prove live promotion/retrieval after restart. A separate-member visibility claim needs a separate invited-member test.
2. Configure an available structured-output model and explicit authorized budget, then run actual role/model verification and the live A/B/C evaluation. The full live benchmark harness remains incomplete; condition C currently reports a blocker.
3. Production authentication/memberships, object-store adapter, aggregate spend controls, resource-isolated parsing and retention/deletion operations are required before public hosting. Production startup is deliberately disabled.
4. Docker is not installed on this workstation. Compose/image startup and POSIX setup are supplied but untested on their target platforms. Native Windows/PostgreSQL setup was exercised.
5. Optional OCR, PDF.js overlays, arbitrary CSV mapping, multi-item manifests, a redaction UI and durable model-stage resume are deferred. Native PDF viewing and source-text alternatives work.
6. Hosted deployment, public repository visibility, recorded demo, registration and submission have not been performed. They must not be represented as complete.

## Resume

Use the sibling `Start-Delivery-Memory.ps1` launcher on this workstation, or README setup on another machine. Open http://127.0.0.1:3000. The local fictional dataset was reset after validation so the first case starts unresolved; historical test receipts and genuine example packets remain in `docs` and `submission/examples`. `.env`, dependencies, database files and private originals are ignored by Git. The database and virtual environment are task-local, preserving unrelated resources. Read `docs/meko-capabilities.md` before enabling live mode.
