# Submission test report

Run date: 2026-12-05. Status applies only to the stated test level and fixtures;
mocked results do not prove live coverage, ChatGPT behavior or directory approval.

| Test | Status | Evidence |
|---|---|---|
| MCP protocol, schemas, tool parity and server instructions | Passed | `tests/test_mcp.py` via local ASGI server and mocked providers; official MCP client session initializes. |
| Tool annotations | Passed locally | `tools/list` asserts `readOnlyHint=true`, `destructiveHint=false`, `openWorldHint=true` on all three discovery tools. Not yet deployed or checked on Railway. |
| Ambiguous geocode | Passed at server level | Mock returns both Springfields in `test_mcp_ambiguous_location_is_not_silently_disambiguated`; model clarification remains untested. |
| Empty/incompatible connectors | Passed at server level | `test_mcp_empty_and_incompatible_are_empty_searches`; empty results are successful, incompatible CCS2 is excluded for CCS1. Existing parity test covers unknown connectors and explicit adapter selection. |
| Unavailable provider | Passed at server level | `test_mcp_upstream_unavailable_is_an_error` returns `GEOAPIFY_UPSTREAM_ERROR`; missing-key and invalid-request paths also tested. |
| Malformed inputs | Passed at server level | `test_mcp_validation_and_origin` rejects invalid limit and routing mode; REST endpoint tests cover invalid payloads. |
| Walking links | Passed at server level | Mocked pair URL has the returned charger/restaurant coordinates and walking mode; its unverified distance flag is false. No actual route quality assessed. |
| ZIP | Passed locally | `tests/test_plugin_package.py` checks deterministic rebuild, original instructions/icon bytes, server URL and case shape. This is not an official schema/portal validation. |
| Agent Plugins schemas | Passed against third-party copy | Both manifests validate with `jsonschema` against the [public schema copies](https://github.com/mem0ai/mem0/tree/main/integrations/agent-plugin-core/build/schemas). Initial validation failed on `skills` and server `extensions`; those fields were removed. See `submission.md` for the unresolved OpenAI authentication-format conflict. This is not official OpenAI submission validation. |
| Mocked P1-P4 server sequences | Passed at server level | Parameterized fixtures exercise geocode, connector-specific 150 kW search and walking route for the four locations; responses are synthetic, not evidence of live locations or recommendations. |
| Positive P1-P5 | Not run end-to-end | No connected ChatGPT reviewer session, real provider responses, or conversation execution. P5 depends on a successful prior search. Local tests cover underlying tool behavior, not these natural-language scenarios. |
| Negative N1-N3 | Not run end-to-end | Server schemas contain no reservation, payment, future occupancy guarantee, or vehicle control tool. Model refusal and lack of unrelated calls require ChatGPT testing. |
| Live Railway and providers | Blocked | DNS resolution of `restaurant-ev-charging.up.railway.app` failed in this environment; real provider keys and deployment configuration were not available. |
| Current official submission schema and URLs | Blocked | `developers.openai.com` DNS failed through both fetch and browser; portal, URL acceptance and recording requirements remain unverified. |
| CI artifact | Not run | Workflow prepared for manual dispatch after review; no workflow run or release created. |

Executed: `.venv/bin/python -m pytest tests/test_mcp.py
tests/test_plugin_package.py tests/test_filtering.py tests/test_geo_endpoints.py
tests/test_endpoint.py -q --disable-warnings` — **54 passed, 1 warning**.
