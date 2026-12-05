# Data-flow and privacy audit

Reviewed 2026-12-05 against the checked-in repository and locally installed
dependencies, not the live Railway configuration or provider accounts. This is
a technical inventory, not legal advice. `PRIVACY.md` and `TERMS.md` are drafts.

## Flow and inputs

1. ChatGPT or an MCP client sends HTTPS JSON-RPC requests to Railway `/mcp`.
   `geocode_location` receives query, limit, language, filter and bias;
   `find_dining_chargers` receives coordinates, radii, connector standards,
   legacy connector flags and other search preferences; `route` receives
   coordinates, mode and details. Tool schemas do not request account IDs,
   vehicle model, name, or conversation content, but clients may place arbitrary
   personal text in the geocoding query. Vehicle details can be inferred from
   selected connectors. The server receives request metadata and the peer IP;
   behind proxies this may not be the original user IP. No server authentication
   or account identity is implemented (`app/mcp_server.py`, `app/schemas.py`,
   `app/main.py`).
2. OpenChargeMap receives search latitude, longitude and radius, result options
   and API key in a GET query. Geoapify receives location text, limit, optional
   language/filter/bias, or waypoint coordinates and mode/details; restaurant
   searches send charger coordinates, radius, categories and bias. Its API key
   is in each GET query (`app/clients/openchargemap.py`, `geoapify.py`).
3. If a Google Places key is configured, Google can receive charger/restaurant
   names, coordinates, search radii, place IDs, field selections, pagination
   tokens and API key in GET queries, even if Yelp is selected for restaurant
   reviews. Yelp, when selected, receives business name, coordinates, radius
   and a bearer API key. Configuration and usage are in `app/main.py`,
   `app/services/search.py`, `app/services/reviews.py` and the provider clients.
   Provider servers also see the originating network address. Google/PlugShare
   search and Maps URLs are returned to clients; clicking them sends their URL
   queries/coordinates to the destination provider.
4. The response is returned to the calling client, including search coordinates,
   businesses, charger details, links and diagnostics. ChatGPT decides what
   conversation content to send as tool inputs and has its own data handling.
   The separate optional `gemini_agent.py` sends the user's conversation and
   function responses to Google's Gemini API and prints tool arguments and
   responses locally. It is not the ChatGPT MCP server.

## Storage and logs

- The application has no code for a user database, persistent search history,
  user files, or configured cache. Async request and response data are held in
  process memory during handling; SlowAPI's default in-process limits storage
  retains per-client rate-limit keys/counters temporarily. `mcp` is stateless
  HTTP. Process memory, OS buffers, dependency internals, and lifetime are not
  guaranteed erased immediately after a request.
- `app/main.py` enables DEBUG for `app.services.search`: rejected business names,
  categories, distances and radius limits are logged. Other logs include business
  names, errors and exception traces (`search.py`, `reviews.py`, `mcp_server.py`,
  `main.py`, `clients/http.py`). Tracebacks can include upstream URLs, query
  parameters or API keys depending on exception text. The application does not
  deliberately log complete MCP request/response bodies, but this is not a
  guarantee that sensitive content never appears in error logs.
- Railway starts Uvicorn with its default access logging (`railway.toml`,
  `Procfile`). Uvicorn access records can contain peer addresses and HTTP method,
  path and query string; direct REST geocode requests put location text in the
  URL. MCP arguments are normally in the POST body, not the URL. Reverse proxy,
  platform and network access logging, log retention, backups, persistent
  volumes, environment settings and access controls cannot be determined from
  this checkout. No Railway account/production logs were inspected.
- `pyproject.toml` has version ranges, not a complete lockfile. The local
  dependency resolution includes `opentelemetry-api` transitively; no telemetry
  exporter, analytics, tracking SDK or error-reporting service is configured in
  application code. Deployed dependency versions and their configuration are
  unverified. Provider logs, retention, analytics, advertising, data sharing
  and model-training policies were not independently verified. No application
  code sells data, uses it for advertising, or trains models; this does not
  establish what other providers do.

## Rights and follow-up

No identity-linked lookup, export, retention schedule or deletion mechanism is
implemented. A user cannot be reliably matched to an in-memory IP counter or
platform log without additional information. Establish a private contact and
document a process to handle access/deletion requests, including Railway and
provider logs, consistent with applicable law. Public GitHub issues are not
appropriate for personal data.

Before publication, the operator should verify Railway's active environment,
proxy/access logs, retention, volumes and provider agreements; determine actual
service identity/contact and data-rights process; and review legal disclosures.
Consider disabling verbose search logging, reviewing access-log configuration,
redacting exception URLs and secrets, and minimizing log retention. These are
recommendations only; no production configuration was changed.
