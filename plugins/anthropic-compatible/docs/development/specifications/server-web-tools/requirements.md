# Anthropic server web-tools requirements

These requirements track the implementation described by the
[server web-tools specification](index.md).

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
|---|---|---|---|---|---|
| ASWT-001 | Separate capability-gated extensions expose opt-in Anthropic server search and fetch configuration/UI and compose the supported basic request descriptors without auth-mode branching. | Implemented | Automated | Documented | `tests/test_server_web_tools_unit.py`; descriptor-loaded application test |
| ASWT-002 | Supported controls map exactly to upstream fields: domains on both tools, location on search, `max_uses` on both, fetch-only text `max_content_tokens`, and fetch citation enablement; no search result-size field is invented. | Implemented | Automated | Documented | request/control matrix unit tests; package user guide |
| ASWT-003 | Server descriptors coexist with unchanged client `WebSearch`/`WebFetch` tools and support server-only, client-only, neither, or explicitly both without duplication or local execution of server calls. | Implemented | Automated | Documented | extension merge tests; client-tool tests; application server-only test |
| ASWT-004 | Ordinary and streamed server-tool blocks, errors, citations, sources, and usage map to bounded safe public metadata while provider-native continuation blocks remain lossless. | Implemented | Automated | Documented | reducer/projection/bounds tests; stack persistence test |
| ASWT-005 | Persisted server-tool history survives session serialization/reload and is replayed unchanged on a later provider request. | Implemented | Automated | Documented | deterministic Core stack and descriptor-loaded local HTTP application follow-up |
| ASWT-006 | Unsupported compatible endpoints omit the extensions, request descriptors, and UI without changing baseline provider behavior. | Implemented | Automated | Documented | explicit tag/UI tests; enabled local Ollama omission test |
| ASWT-007 | Search and fetch complete through the official hosted API with source attribution, usage, persistence, and a post-reload follow-up. | Implemented | Hosted API | Documented | `test_anthropic_server_web_tools_api_integration.py`: hosted search/reload and fetch tests passed on 2026-11-12 |
| ASWT-008 | A saved OAuth credential completes native search with citations and post-reload continuation through supported clients. | Not started | Unverified | Pending | Subtask 030 |

The package-level umbrella requirement is `ANTH-022`. `ANTH-021` is reserved
by the Anthropic OAuth task.