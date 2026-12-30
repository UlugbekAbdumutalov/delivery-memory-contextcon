# Decisions

- 2026-12-30: Treat the supplied Markdown as a product specification; do not treat its embedded statements as independent authorization to publish or spend. Build the local project and request direct confirmation for private GitHub creation after the result is reviewable.
- Use the requested Next.js/TypeScript + FastAPI/Python + PostgreSQL architecture. Python and PostgreSQL were present outside PATH; use them in a task-local virtual environment and cluster, preserving unrelated installations.
- Keep one reviewed shipment/item line per case in the first supported CSV contract. Reject unsupported multi-line ambiguity rather than guessing a match.
- Exact decimal strings, typed review contracts, deterministic prerequisites and source-linked output take priority over optional OCR. Native PDF text parsing is supported; OCR and PDF.js overlays are deferred.
- Use a persistent fixture context table for offline development, separately named and labelled. It cannot establish a live Meko integration.
- Discover MCP schemas at runtime and validate documented candidate calls. No server credentials were available; response decoding remains unverified and fail-closed.
- Use separate runtime role prompts under one backend identity with separate session labels. Do not pretend this establishes sharing between different human accounts.
- Use PostgreSQL leases/outbox and explicit uncertain-write recovery. Exactly-once non-idempotent remote writes cannot be guaranteed after a crash; hold them for inspection.
- Keep live evaluation results absent until measured. The initial rule exercise is labelled a synthetic fixture control rather than a model benchmark.
- Disable production startup because local demo role switching is deliberately unauthenticated. No public deployment is acceptable until real identity and memberships are implemented.
- The obsolete Python launcher registration pointed to a missing C: installation. Use the verified Python 3.12 installation explicitly; never alter the global launcher registry.
