from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
import respx
from httpx import Response
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.main import app, limiter
from test_endpoint import _geoapify_features, _ocm_station

HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


async def rpc(client, method, params=None):
    response = await client.post(
        "/mcp",
        headers=HEADERS,
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
    )
    assert response.status_code == 200, response.text
    return response.json()["result"]


async def call(client, name, arguments):
    return await rpc(client, "tools/call", {"name": name, "arguments": arguments})


@pytest.mark.parametrize("host", [
    "restaurant-ev-charging.up.railway.app",
    "web-production-1f8a2.up.railway.app",
])
async def test_mcp_public_hosts(test_client, host):
    url = f"https://{host}/mcp"
    headers = {**HEADERS, "Origin": f"https://{host}"}
    response = await test_client.post(url, headers=headers, json={
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26", "capabilities": {},
            "clientInfo": {"name": "test", "version": "1"},
        },
    })
    assert response.status_code == 200, response.text
    assert response.json()["result"]["serverInfo"]["name"] == "Restaurant EV Charging"
    response = await test_client.post(url, headers=headers, json={
        "jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {},
    })
    assert response.status_code == 200, response.text
    assert {tool["name"] for tool in response.json()["result"]["tools"]} == {
        "find_dining_chargers", "geocode_location", "route",
    }


async def test_mcp_rejects_untrusted_host(test_client):
    response = await test_client.post("https://evil.example/mcp", headers=HEADERS, json={})
    assert response.status_code == 421


@respx.mock
async def test_mcp_protocol_and_parity(test_client, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    limiter.reset()
    respx.get("https://api.openchargemap.io/v3/poi").mock(return_value=Response(200, json=[
        _ocm_station(station_id=100, power_kw=150, connection_type_id=32, connection_title="CCS Type 1"),
        _ocm_station(station_id=101, power_kw=150, connection_type_id=33, connection_title="CCS Type 2"),
        _ocm_station(station_id=102, power_kw=150, connection_type_id=0, connection_title="CCS"),
    ]))
    respx.get("https://api.geoapify.com/v2/places").mock(return_value=Response(200, json=_geoapify_features()))
    geocode = respx.get("https://api.geoapify.com/v1/geocode/search").mock(return_value=Response(200, json={
        "features": [{"properties": {"formatted": "Istanbul", "lat": 41, "lon": 29}}]
    }))
    routing = respx.get("https://api.geoapify.com/v1/routing").mock(return_value=Response(200, json={
        "features": [{"properties": {"distance": 1000, "time": 100}, "geometry": None}]
    }))
    init = await rpc(test_client, "initialize", {
        "protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}
    })
    assert init["serverInfo"]["name"] == "Restaurant EV Charging"
    tools = (await rpc(test_client, "tools/list"))["tools"]
    assert {t["name"] for t in tools} == {"find_dining_chargers", "geocode_location", "route"}
    for tool in tools:
        assert tool["annotations"]["readOnlyHint"] is True
        assert tool["annotations"]["destructiveHint"] is False
        assert tool["annotations"]["openWorldHint"] is True
    dining_tool = next(t for t in tools if t["name"] == "find_dining_chargers")
    assert "connector_standards" in dining_tool["inputSchema"]["properties"]
    args = {"latitude": 51.467, "longitude": -109.156, "connector_standards": ["CCS1", "NACS"]}
    rest = await test_client.post("/find-dining-chargers", json=args)
    result = await call(test_client, "find_dining_chargers", args)
    assert result["structuredContent"] == rest.json()
    chargers = [result["structuredContent"]["results"][0]["charger"], *result["structuredContent"]["results"][0]["other_close_chargers"]]
    assert {c["openchargemap_url"].rsplit("/", 1)[-1] for c in chargers} == {"100", "102"}
    unknown = next(c for c in chargers if c["openchargemap_url"].endswith("/102"))
    assert unknown["compatibility_status"] == "unknown"
    assert unknown["connector_types"][0]["standard"] == "UNKNOWN"
    adapted = await call(test_client, "find_dining_chargers", {**args, "connector_standards": ["CCS1", "CCS2", "NACS"]})
    chargers = [adapted["structuredContent"]["results"][0]["charger"], *adapted["structuredContent"]["results"][0]["other_close_chargers"]]
    assert {c["openchargemap_url"].rsplit("/", 1)[-1] for c in chargers} == {"100", "101", "102"}

    geo = await call(test_client, "geocode_location", {
        "query": "Istanbul", "limit": 2, "lang": "en", "filter": "countrycode:tr", "bias": "countrycode:tr"
    })
    assert geo["structuredContent"]["results"][0]["coordinates"] == {"lat": 41, "lon": 29}
    assert geocode.calls.last.request.url.params["filter"] == "countrycode:tr"
    assert geocode.calls.last.request.url.params["bias"] == "countrycode:tr"
    routed = await call(test_client, "route", {
        "waypoints": [{"lat": 41, "lon": 29}, {"lat": 42, "lon": 30}], "mode": "walk", "details": False
    })
    assert routed["structuredContent"]["total_distance_m"] == 1000
    assert routing.calls.last.request.url.params["mode"] == "walk"
    assert "details" not in routing.calls.last.request.url.params
    assert "test_ocm_key" not in json.dumps(result)
    assert "test_geo_key" not in json.dumps(geo)
    limiter.reset()


@respx.mock
async def test_mcp_ambiguous_location_is_not_silently_disambiguated(test_client):
    respx.get("https://api.geoapify.com/v1/geocode/search").mock(return_value=Response(200, json={
        "features": [
            {"properties": {"formatted": "Springfield, Illinois, USA", "lat": 39.8, "lon": -89.6}},
            {"properties": {"formatted": "Springfield, Missouri, USA", "lat": 37.2, "lon": -93.3}},
        ]
    }))
    result = await call(test_client, "geocode_location", {"query": "Springfield"})
    assert result["structuredContent"]["total"] == 2
    assert [r["formatted"] for r in result["structuredContent"]["results"]] == [
        "Springfield, Illinois, USA", "Springfield, Missouri, USA"
    ]


@respx.mock
async def test_mcp_empty_and_incompatible_are_empty_searches(test_client):
    limiter.reset()
    stations = respx.get("https://api.openchargemap.io/v3/poi").mock(return_value=Response(200, json=[]))
    args = {"latitude": 51.467, "longitude": -109.156, "connector_standards": ["CCS1"]}
    empty = await call(test_client, "find_dining_chargers", args)
    assert not empty.get("isError")
    assert empty["structuredContent"]["results"] == []
    stations.mock(return_value=Response(200, json=[
        _ocm_station(station_id=101, power_kw=150, connection_type_id=33, connection_title="CCS Type 2")
    ]))
    incompatible = await call(test_client, "find_dining_chargers", args)
    assert incompatible["structuredContent"]["results"] == []
    assert incompatible["structuredContent"]["diagnostics"]["qualifying_chargers"] == 0
    limiter.reset()


@respx.mock
async def test_mcp_upstream_unavailable_is_an_error(test_client):
    respx.get("https://api.geoapify.com/v1/geocode/search").mock(return_value=Response(503))
    result = await call(test_client, "geocode_location", {"query": "Red Deer, Alberta"})
    assert result["isError"]
    assert "GEOAPIFY_UPSTREAM_ERROR" in result["content"][0]["text"]


@respx.mock
async def test_mcp_walking_url_matches_result_coordinates(test_client):
    limiter.reset()
    respx.get("https://api.openchargemap.io/v3/poi").mock(return_value=Response(200, json=[
        _ocm_station(station_id=100, power_kw=150, connection_type_id=32, connection_title="CCS Type 1")
    ]))
    respx.get("https://api.geoapify.com/v2/places").mock(return_value=Response(200, json=_geoapify_features()))
    result = await call(test_client, "find_dining_chargers", {
        "latitude": 51.467, "longitude": -109.156, "connector_standards": ["CCS1"],
        "restaurant_radius_m": 2000,
    })
    pair = result["structuredContent"]["results"][0]
    query = parse_qs(urlparse(pair["distance"]["google_maps_walking_url"]).query)
    assert query["origin"] == ["51.4672,-109.1571"]
    assert query["destination"] == [f'{pair["restaurant"]["latitude"]},{pair["restaurant"]["longitude"]}']
    assert query["travelmode"] == ["walking"]
    assert pair["distance"]["walking_distance_verified"] is False
    limiter.reset()


@pytest.mark.parametrize(
    "query,latitude,longitude,standard,connection_id,connection_title",
    [
        ("Red Deer, Alberta, Canada", 52.27, -113.81, "CCS1", 32, "CCS Type 1"),
        ("Gaziantep, Turkey", 37.07, 37.38, "CCS2", 33, "CCS Type 2"),
        ("Hatay Airport, Turkey", 36.36, 36.28, "CCS2", 33, "CCS Type 2"),
        ("Calgary, Alberta, Canada", 51.05, -114.07, "CCS1", 32, "CCS Type 1"),
    ],
)
@respx.mock
async def test_mcp_reviewer_search_sequence_with_mocked_providers(
    test_client, query, latitude, longitude, standard, connection_id, connection_title
):
    limiter.reset()
    geocode = respx.get("https://api.geoapify.com/v1/geocode/search").mock(return_value=Response(200, json={
        "features": [{"properties": {"formatted": query, "lat": latitude, "lon": longitude}}]
    }))
    station = _ocm_station(station_id=100, power_kw=150, connection_type_id=connection_id, connection_title=connection_title)
    station["AddressInfo"].update({"Latitude": latitude, "Longitude": longitude})
    respx.get("https://api.openchargemap.io/v3/poi").mock(return_value=Response(200, json=[station]))
    places = _geoapify_features()
    for place in places["features"]:
        place["properties"].update({"lat": latitude + 0.001, "lon": longitude + 0.001})
    respx.get("https://api.geoapify.com/v2/places").mock(return_value=Response(200, json=places))
    routing = respx.get("https://api.geoapify.com/v1/routing").mock(return_value=Response(200, json={
        "features": [{"properties": {"distance": 250, "time": 300}, "geometry": None}]
    }))

    geo = await call(test_client, "geocode_location", {"query": query})
    coordinates = geo["structuredContent"]["results"][0]["coordinates"]
    assert geocode.calls.last.request.url.params["text"] == query
    result = await call(test_client, "find_dining_chargers", {
        "latitude": coordinates["lat"], "longitude": coordinates["lon"],
        "connector_standards": [standard], "restaurant_radius_m": 2000,
    })
    pair = result["structuredContent"]["results"][0]
    assert pair["charger"]["compatibility_status"] == "compatible"
    assert pair["charger"]["connector_types"][0]["standard"] == standard
    assert pair["charger"]["connector_types"][0]["power_kw"] == 150
    directions = parse_qs(urlparse(pair["distance"]["google_maps_walking_url"]).query)
    assert directions["origin"] == [f"{latitude},{longitude}"]
    assert directions["travelmode"] == ["walking"]
    destination_lat, destination_lon = map(float, directions["destination"][0].split(","))
    walk = await call(test_client, "route", {
        "waypoints": [{"lat": latitude, "lon": longitude}, {"lat": destination_lat, "lon": destination_lon}],
        "mode": "walk",
    })
    assert walk["structuredContent"]["total_distance_m"] == 250
    assert walk["structuredContent"]["total_duration_s"] == 300
    assert routing.calls.last.request.url.params["mode"] == "walk"
    limiter.reset()


@respx.mock
async def test_mcp_shares_rest_dining_rate_limit(test_client):
    limiter.reset()
    respx.get("https://api.openchargemap.io/v3/poi").mock(return_value=Response(200, json=[]))
    args = {"latitude": 41, "longitude": 29}
    for _ in range(10):
        assert (await test_client.post("/find-dining-chargers", json=args)).status_code == 200
        assert not (await call(test_client, "find_dining_chargers", args)).get("isError")
    exceeded = await call(test_client, "find_dining_chargers", args)
    assert exceeded["isError"]
    assert "RATE_LIMIT_EXCEEDED" in exceeded["content"][0]["text"]
    assert (await test_client.post("/find-dining-chargers", json=args)).status_code == 429
    limiter.reset()


async def test_mcp_validation_and_origin(test_client):
    result = await call(test_client, "geocode_location", {"query": "x", "limit": 11})
    assert result["isError"]
    result = await call(test_client, "route", {"waypoints": [{"lat": 1, "lon": 2}, {"lat": 3, "lon": 4}], "mode": "invalid"})
    assert result["isError"]
    assert "INVALID_REQUEST" in result["content"][0]["text"]
    response = await test_client.post("/mcp", headers={**HEADERS, "Origin": "https://evil.example"}, json={})
    assert response.status_code == 403


async def test_official_mcp_client_and_safe_errors(test_client, monkeypatch):
    async with streamable_http_client("http://testserver/mcp", http_client=test_client) as (read, write, _):
        async with ClientSession(read, write) as session:
            initialized = await session.initialize()
            expected = (Path(__file__).resolve().parent.parent / "chatgpt_instructions_short.txt").read_text(encoding="utf-8")
            assert initialized.instructions == expected
            assert {tool.name for tool in (await session.list_tools()).tools} == {
                "find_dining_chargers", "geocode_location", "route"
            }
            monkeypatch.setattr(app.state.geo_client, "is_configured", lambda: False)
            result = await session.call_tool("geocode_location", {"query": "Istanbul"})
            assert result.isError
            assert "GEOAPIFY_NOT_CONFIGURED" in result.content[0].text
