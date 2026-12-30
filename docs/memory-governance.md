# Governed reusable facts

PostgreSQL is the approval authority. The context provider is a retrieval/publication layer, not a second approval registry.

A unit-conversion candidate identifies workspace, supplier, item, packaging version, units, decimal factor, validity range (or explicit open end), source document version/anchor and creator. Approval adds approver, timestamp, approval ID and canonical revision. Publication records actual returned identifiers and mode.

Approval and outbox creation are atomic. The UI distinguishes candidate, approved-local, published fixture/live and superseded. The sharing dialog explains team visibility and the one-way private-to-shared promotion before the approver confirms. A model cannot approve or promote a fact.

Retrieval checks workspace, exact supplier/item/packaging, dates, approval, source version and canonical revision/value. A similarity score does not satisfy those checks. Conflicting approved conversions block comparison. Supersession changes the old canonical status/revision, so stale remote content cannot be used by arithmetic or future packet approvals.

Approved-local facts may support an explicit manual-review path before successful publication; the result labels their origin. A live retrieval outage produces Degraded and never reports fixture recall. Previously published facts are not silently reused from a local mirror when live retrieval fails.

Knowledge is limited to compact approved structured facts and private-source references. Uploaded originals and whole case payloads are not copied into shared memory. Agent-event persistence stores source/fact IDs and validated outputs. No private reasoning is requested or retained. Evaluation context must use a dedicated datapack; business and evaluation facts must not share a namespace.
