# Privacy policy (draft)

**Draft for owner review; not yet published or effective.** This describes the
EV Charging Restaurant Finder MCP service, not ChatGPT or other providers'
services. Do not send sensitive information that is not needed for a search.

The service receives the tool arguments ChatGPT or another client sends:
location queries, coordinates and route waypoints, connector standards and
search preferences. The server does not define fields for a user account,
vehicle identity or conversation history, although a free-text query may contain
personal information. Network infrastructure receives the connecting client's
IP address; it may be a proxy's rather than the end user's. ChatGPT's handling
of conversations is governed by OpenAI's own policies.

The application processes requests and results in memory. The checked-in server
does not implement a user database or persistent search-history store. It uses
an in-memory per-IP rate limiter. Server and hosting logs can nevertheless
retain information: logs can contain business names, approximate distances,
request paths, IP addresses, errors or, in exception traces, request details.
Railway's logging and retention settings have not been verified.

To answer requests, the service sends location queries and waypoints to
Geoapify, search coordinates to OpenChargeMap, and, when configured, business
names or coordinates to Google Places and/or Yelp. These providers receive
requests from the server and may log or retain them under their own policies.
Links to Google Maps, OpenChargeMap, and Google/PlugShare search lead to
third-party services when opened. Optional Gemini command-line tooling is a
separate client and sends conversations and tool results to Google.

The checked-in service has no advertising, data-sale or model-training feature.
We cannot verify independent practices of Railway, OpenAI or third-party
providers from this repository. Retention and deletion of their logs are subject
to their policies and configuration.

For support, use the [project issues page](https://github.com/jeabraham/restaurant_ev_charging/issues).
Issues are public: do not post personal data there. A private contact and a
process for access/deletion requests still need to be established by the owner.
See [the data-flow audit](docs/privacy-audit.md) for limitations.
