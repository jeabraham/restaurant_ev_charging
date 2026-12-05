from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from functools import wraps
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Request
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import Field, ValidationError
from slowapi.errors import RateLimitExceeded

from app.errors import ApiError
from app.schemas import FindDiningChargersRequest, GeoRouteRequest, RouteWaypoint

logger = logging.getLogger(__name__)
Standard = Literal["CCS1", "CCS2", "NACS", "J1772", "TYPE2"]


def safe_tool(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except ApiError as exc:
            raise ValueError(f"{exc.code}: {exc.message}") from None
        except RateLimitExceeded:
            raise ValueError("RATE_LIMIT_EXCEEDED: 20 dining searches per minute per IP.") from None
        except ValidationError as exc:
            raise ValueError(f"INVALID_REQUEST: {exc}") from None
        except Exception:
            logger.exception("MCP tool failed")
            raise ValueError("INTERNAL_SERVER_ERROR: An unexpected internal error occurred.") from None

    return wrapper


def create_mcp_server(
    dining_search: Callable[[Request, FindDiningChargersRequest], Awaitable[dict]],
    geocode: Callable[..., Awaitable[dict]],
    route_service: Callable[[GeoRouteRequest], Awaitable[dict]],
) -> FastMCP:
    mcp = FastMCP(
        "Restaurant EV Charging",
        instructions=(Path(__file__).resolve().parent.parent / "chatgpt_instructions_short.txt").read_text(encoding="utf-8"),
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            allowed_hosts=["restaurant-ev-charging.up.railway.app", "web-production-1f8a2.up.railway.app", "localhost:*", "127.0.0.1:*", "[::1]:*", "testserver"],
            allowed_origins=["https://restaurant-ev-charging.up.railway.app", "https://web-production-1f8a2.up.railway.app", "http://localhost:*", "http://127.0.0.1:*", "http://[::1]:*"],
        ),
    )
    read_only = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True)

    @mcp.tool(structured_output=True, annotations=read_only)
    @safe_tool
    async def find_dining_chargers(
        latitude: Annotated[float, Field(ge=-90, le=90)],
        longitude: Annotated[float, Field(ge=-180, le=180)],
        ctx: Context,
        radius_km: Annotated[float, Field(gt=0, le=100)] = 10,
        restaurant_radius_m: Annotated[int, Field(gt=0, le=2000)] = 500,
        preferred_radius_m: Annotated[int, Field(gt=0, le=2000)] = 800,
        nacs: bool = True,
        ccs: bool = True,
        l2: bool = False,
        tesla_only: bool = False,
        include_fast_food: bool = True,
        max_results: Annotated[int, Field(gt=0, le=200)] = 30,
        connector_standards: Annotated[list[Standard] | None, Field(min_length=1, description="Vehicle-compatible connector standards, including suitable adapters; overrides nacs, ccs and l2. Use CCS1 and NACS for a North American Mach-E with a NACS adapter, not CCS2.")] = None,
    ) -> dict[str, Any]:
        """Find restaurant and charger pairs; returns the REST search results, tiers, diagnostics and links."""
        payload = FindDiningChargersRequest(
            latitude=latitude, longitude=longitude, radius_km=radius_km,
            restaurant_radius_m=restaurant_radius_m, preferred_radius_m=preferred_radius_m,
            nacs=nacs, ccs=ccs, l2=l2, tesla_only=tesla_only,
            include_fast_food=include_fast_food, max_results=max_results,
            connector_standards=connector_standards,
        )
        request = ctx.request_context.request
        if not isinstance(request, Request):
            raise RuntimeError("HTTP request context unavailable")
        return await dining_search(request, payload)

    @mcp.tool(structured_output=True, annotations=read_only)
    @safe_tool
    async def geocode_location(
        query: Annotated[str, Field(min_length=1)],
        limit: Annotated[int, Field(ge=1, le=10)] = 5,
        lang: Annotated[str | None, Field(min_length=2, max_length=10)] = None,
        filter: Annotated[str | None, Field(min_length=1)] = None,
        bias: Annotated[str | None, Field(min_length=1)] = None,
    ) -> dict[str, Any]:
        """Geocode a location; returns query, total and normalized results."""
        return await geocode(query=query, limit=limit, lang=lang, filter=filter, bias=bias)

    @mcp.tool(structured_output=True, annotations=read_only)
    @safe_tool
    async def route(
        waypoints: Annotated[list[RouteWaypoint], Field(min_length=2)],
        mode: str = "drive",
        details: bool = True,
    ) -> dict[str, Any]:
        """Route through waypoints; returns distance, duration, geometry and legs."""
        return await route_service(GeoRouteRequest(waypoints=waypoints, mode=mode, details=details))

    return mcp
