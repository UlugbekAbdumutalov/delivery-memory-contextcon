# Delivery Memory

Small operations teams often reconcile dispatch quantities, receipt events and packaging definitions across disconnected documents. Delivery Memory makes that review inspectable: every quantity cites a source, arithmetic runs in exact code, unknown prerequisites remain unknown and a human approves the packet revision.

The intended memory demonstration is a supplier/item/packaging/date-specific conversion approved from a fictional specification, published through Meko, then retrieved by a different runtime role in a fresh session. Another supplier must not inherit that mapping. Incremental receipts are added without counting duplicate events.

Current implementation: working hosted fixture MVP with persistent PostgreSQL state and sample documents, human review, deterministic reconciliation, governed fixture context and immutable PDF/JSON exports. The public Vercel demo isolates each visitor and accepts only supplied fictional documents. **Live Meko/model integration and live evaluation remain unverified.** This project must not be presented as a completed live Meko integration.

Demo: https://delivery-memory-contextcon.vercel.app

Public source: https://github.com/UlugbekAbdumutalov/delivery-memory-contextcon

Suggested theme: Best Auditability - Show Your Work. The source review, deterministic findings, rejected memories, human approval and versioned packet make the review trail inspectable. The fixture memory implementation does not satisfy the required live Meko proof yet.

The market need and willingness to pay are hypotheses, not validated customer research. This app neither files claims nor determines fault, admissibility or entitlement. Original synthetic documents and honest unresolved findings are central to the demo.
