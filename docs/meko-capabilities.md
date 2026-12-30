# Meko capability discovery and readiness

**Live verification pending.** No Meko credentials or project datapack were available. No authenticated server tool list, successful promotion, cross-role recall or multi-member visibility was observed. The directory search found no Meko connector.

Official documentation checked 30 December 2026: [MCP reference](https://docs.mekodata.ai/reference/mcp-server/), [connect](https://docs.mekodata.ai/use-meko/connect/), [datapacks](https://docs.mekodata.ai/concepts/datapacks/), [observability](https://docs.mekodata.ai/use-meko/observability/), [trace/resume](https://docs.mekodata.ai/build-agentic-apps/trace-and-resume/), [programmatic link](https://docs.mekodata.ai/integrations/connect-programmatically/), and [repository](https://github.com/yugabyte/meko). The programmatic link redirected to a page without readable content; it was not used as an API contract.

Documented endpoint: `https://mcp.mekodata.ai/mcp`. Requests need Bearer authentication and User-Agent; `datapack_id` scopes tools. A maintainer/owner promotes personal memory into collective knowledge. The reference lists bounded lifetime Free allowances; actual account usage/limits remain unknown. No separate trace REST API is assumed.

The installed MCP client version is pinned in requirements. The **server version and actual schemas remain unknown**. `npm run meko:discover` records those after authenticated connection. Before every adapter call, discovery must expose the named capability and its current JSON schema must accept the arguments. Unexpected response shapes stop the operation; documented names are not represented as verified live schemas.

| Application abstraction                       | Documented candidate mechanism                           | Observed result                         |
| --------------------------------------------- | -------------------------------------------------------- | --------------------------------------- |
| discoverCapabilities                          | MCP initialize + tools/list                              | Not connected                           |
| saveCandidateLearning                         | memory_add                                               | Not executed                            |
| publishApprovedLearning                       | memory_promote after explicit human sharing confirmation | Not executed                            |
| searchApprovedKnowledge / getApprovedLearning | knowledgebase_search, canonical registry validation      | Not executed                            |
| recordAgentEvent                              | conversation_create + conversation_add_message           | Not executed                            |
| storeArtifactReference                        | saved conversation reference only                        | Binary artifact storage not implemented |
| inspectIntegrationHealth                      | MCP connection/discovery                                 | Not verified                            |
| technical traces                              | Portal Observe                                           | Not inspected                           |

The live adapter contains conservative response-decoding assumptions for IDs and search hits. These must be adjusted to sanitized real responses after discovery. It never substitutes fixture context. It persists only allowed receipt identifiers and factual input/output summaries; it does not request or store private reasoning.

`npm run test:meko-live` requires explicit opt-in and an already approved/published fictional fact. It opens fresh clients/sessions and saves a sanitized receipt only after retrieval. Distinct software role labels under one backend account are the initial identity model. A separate member's visibility still needs a real invited-member test. No invitation is sent automatically.

Remote update/unpublish, artifact bytes, source upload and provider deletion have not been verified or implemented. Superseded canonical records are rejected locally even if old remote hits remain searchable. Human recovery is required after an uncertain external write.
