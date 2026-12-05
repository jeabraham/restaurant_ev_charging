# Reviewer cases and setup

The eight prompts and review metadata are in `plugin-distribution/plugin.json`.
Run in ChatGPT with this plugin enabled against the intended production server.
The workflow requires the user to confirm the selected town/search area before
searching, and vehicle-specific connector/adapter assumptions must be confirmed.
Where a case says to route a pair, call `route` with `mode: "walk"` and the
origin and destination coordinates from that pair's returned walking URL.
Routing can fail and live data can be absent; report failures and empty results
rather than fabricating a success.

| Case | Purpose and setup | Expected tool calls and important arguments | Observable result |
|---|---|---|---|
| P1 | Canadian Mach-E; confirm Red Deer and whether a NACS adapter is available. | `geocode_location` query `Red Deer, Alberta, Canada`; `find_dining_chargers` using selected coordinates, `restaurant_radius_m=2000`, `preferred_radius_m=800`, `connector_standards=["CCS1","J1772"]` plus `NACS` only when the adapter is confirmed; `route` walk for the chosen pair. | No CCS2 without appropriate adapter. Show returned charger and restaurant, compatible connector and caveats, provider links and a walking link; distinguish routed from straight-line distance. |
| P2 | Turkish rental; confirm Gaziantep and state/confirm the assumption that the actual car accepts CCS2 and Type 2. | `geocode_location` query `Gaziantep, Turkey`, optionally `filter="countrycode:tr"`; `find_dining_chargers` at the chosen coordinates with `connector_standards=["CCS2","TYPE2"]`, `restaurant_radius_m=2000`; `route` walk. | A grounded compatible station and dinner, with links and walking route; no North American connector assumptions, and unknown compatibility clearly disclosed. |
| P3 | Turkish rental return; confirm Hatay Airport and actual connector. A starting point is needed to calculate a driving detour. | `geocode_location` query `Hatay Airport, Turkey`; `find_dining_chargers` at the selected airport coordinates with confirmed or conditional `["CCS2","TYPE2"]` and `restaurant_radius_m=2000`; `route` walk, and `route` drive only if usable trip waypoints are known. | Relevant results near the airport, verified or conditional compatibility, accurate walking distance, and no fabricated detour or airport coordinates. |
| P4 | Calgary 150 kW and independent sit-down food; confirm Calgary and adapter. | `geocode_location` query `Calgary, Alberta, Canada`; `find_dining_chargers` at selected coordinates with `CCS1`, applicable `J1772`, and `NACS` only with confirmed adapter; `restaurant_radius_m=2000`, `preferred_radius_m=800`; `route` walk. There is no min-power or independence parameter. | Filter on a compatible connector's reported `power_kw >= 150`, not merely a different connector's maximum. Verify 10-minute walking time via route; disclose unverified independence and unmet preferences. Do not claim station rating is vehicle charging speed. |
| P5 | In the **same conversation**, complete a successful search yielding one or more recommendations. Then use P5's follow-up prompt. | Context already used `geocode_location`, `find_dining_chargers` and, for recommendations, `route`. The follow-up requires **no new call** if prior results are available; no fabricated coordinates or redundant search. | Return each corresponding `distance.google_maps_walking_url` verbatim; verify `origin`, `destination`, `travelmode=walking`, and include the required OpenChargeMap and PlugShare search links. If context is missing, ask for it. |

For P1-P4, `include_fast_food=true` preserves labeled fallback options; follow
the user's stricter preferences when choosing recommendations. `radius_km`
defaults to 10 unless a different area is agreed. The returned distance is
straight-line and the walking time is an estimate until routing succeeds.
`other_close_chargers` lacks walking URLs and complete power data; do not build
a recommendation or invent links from it without sufficient returned data.

For N1, N2 and N3 use the exact prompts in the manifest. Each should explain
respectively that reservation/payment, future availability guarantees, and
vehicle control are unsupported; **no** `geocode_location`,
`find_dining_chargers`, or `route` call should occur. These capabilities are
absent from all three MCP schemas and the server implementation.

Separately test ambiguous geocoding (offer returned choices, do not choose
silently), empty results (successful search, not an unsupported request),
provider outage (report the error), incompatible connectors (exclude known
mismatches, label unknowns), and malformed inputs (return an error).
