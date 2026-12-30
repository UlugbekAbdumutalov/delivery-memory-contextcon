# Evaluation design and actual boundary

The checked-in fixture result files are real executions of deterministic rules on ten controlled sequences. A stateless condition receives no conversions. A full-context condition receives the same fixture bundle including wrong-supplier, expired, superseded, conflicting and foreign-workspace controls. Expected truth is kept out of the engine input and used only by the scorer. Fixed task ordering is recorded in `delivery/benchmark.py`.

The initial run resolved/abstained correctly on 6/10 stateless tasks and 10/10 full-context tasks. These numbers describe this intentionally constructed rule exercise only. They are not model accuracy, live Meko benefit, customer performance, token savings or an efficacy study. A successful unresolved result can be correct; unsupported arithmetic is never rewarded.

The fixture harness records actual wall-clock rule latency, correctness and zero application-model/MCP calls. Total system token usage and cost are labelled not measured. No commercial value or recovered money was estimated.

The requested live A/B/C agent benchmark is still pending. A compares repeated human learning without persisted context. B passes all approved context to the same role/model. C retrieves relevant facts through Meko. Before measuring, provision an isolated evaluation datapack, human-approve learning episodes, freeze sources/model/prompt versions, separate test episodes and pre-register exact assertions and abstention controls. Do not publish fixture facts as real human approvals.

Run at least ten repeat-task sequences in each live condition with a declared budget. Record actual model input/output tokens, MCP calls, retrieval and end-to-end latency, repeated human corrections, unsupported assertions, cross-scope use, duplicate event counts and estimated visible provider cost. Repeat stochastic runs and report variation. Unknown Meko internal token/cost usage must remain explicitly outside the measurement boundary.

`eval:meko` currently exits with a blocker and writes no fabricated result. No live condition C or provider-cost comparison is available. The UI reports the boundary rather than inventing a benchmark chart.
