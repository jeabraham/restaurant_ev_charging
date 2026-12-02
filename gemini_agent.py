#!/usr/bin/env python3
"""Interactive Gemini agent that uses the Restaurant EV Charging API as a tool."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

from google import genai
from google.genai import types
import httpx

_INSTRUCTIONS_PATH = pathlib.Path(__file__).parent / "gemini_instructions.md"
_USE_RICH = os.getenv("USE_RICH") == "1"


def _print_response(text: str) -> None:
    if _USE_RICH:
        try:
            subprocess.run(["rich", "--markdown", "-"], input=text.encode(), check=False)
            return
        except FileNotFoundError:
            pass
    print(f"Gemini: {text}\n")

API_URL = os.getenv("RESTAURANT_EV_API_URL", "http://127.0.0.1:8000")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")

_TOOLS = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="geocode_address",
            description="Convert a street address or place name into latitude and longitude coordinates.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "address": types.Schema(
                        type=types.Type.STRING,
                        description="The street address or place name to geocode.",
                    ),
                },
                required=["address"],
            ),
        ),
        types.FunctionDeclaration(
            name="route_waypoints",
            description=(
                "Calculate route summary (distance, duration, geometry, and optional legs/steps) "
                "between two or more waypoints. Use after geocoding place names."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "waypoints": types.Schema(
                        type=types.Type.ARRAY,
                        description="At least two waypoints in travel order.",
                        items=types.Schema(
                            type=types.Type.OBJECT,
                            properties={
                                "lat": types.Schema(type=types.Type.NUMBER, description="Latitude (-90 to 90)."),
                                "lon": types.Schema(type=types.Type.NUMBER, description="Longitude (-180 to 180)."),
                            },
                            required=["lat", "lon"],
                        ),
                    ),
                    "mode": types.Schema(
                        type=types.Type.STRING,
                        description="Travel mode (default: drive).",
                    ),
                    "details": types.Schema(
                        type=types.Type.BOOLEAN,
                        description="Include leg/step details (default: true).",
                    ),
                },
                required=["waypoints"],
            ),
        ),
        types.FunctionDeclaration(
            name="find_dining_chargers",
            description=(
                "Find restaurants located near DC fast EV chargers at a given location. "
                "Returns matched restaurant–charger pairs with distances, OpenChargeMap URLs, and PlugShare URLs. "
                "Requires latitude and longitude — use geocode_address first if you only have an address."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "latitude": types.Schema(
                        type=types.Type.NUMBER,
                        description="Latitude of the search centre (-90 to 90).",
                    ),
                    "longitude": types.Schema(
                        type=types.Type.NUMBER,
                        description="Longitude of the search centre (-180 to 180).",
                    ),
                    "radius_km": types.Schema(
                        type=types.Type.NUMBER,
                        description="Search radius for chargers in km (default 10, max 100).",
                    ),
                    "restaurant_radius_m": types.Schema(
                        type=types.Type.INTEGER,
                        description="Max metres between a charger and a restaurant (default 500, max 2000). Use 2000 to also surface the 'distant_good' fallback tier.",
                    ),
                    "preferred_radius_m": types.Schema(
                        type=types.Type.INTEGER,
                        description="Comfortable walking distance in metres (default 800). Results within this range at a fast charger are tier 'primary'; farther ones become 'distant_good'.",
                    ),
                    "include_fast_food": types.Schema(
                        type=types.Type.BOOLEAN,
                        description="Include fast-food/chain restaurants (default true). Keep true so the 'fast_food' fallback tier is available when no good independent restaurant exists.",
                    ),
                    "nacs": types.Schema(
                        type=types.Type.BOOLEAN,
                        description="Include NACS/Tesla connectors (default true).",
                    ),
                    "ccs": types.Schema(
                        type=types.Type.BOOLEAN,
                        description="Legacy broad CCS filter (both CCS1 and CCS2); not proof of vehicle compatibility.",
                    ),
                    "connector_standards": types.Schema(
                        type=types.Type.ARRAY,
                        description="Only standards the vehicle can use, including suitable adapters: CCS1, CCS2, NACS, J1772, TYPE2. Overrides nacs, ccs and l2.",
                        items=types.Schema(type=types.Type.STRING),
                    ),
                    "l2": types.Schema(
                        type=types.Type.BOOLEAN,
                        description="Include Level 2 AC chargers (default false). L2 chargers (7–22 kW) are too slow for a typical dining stop — only use this for overnight stays or when the user specifically asks for L2.",
                    ),
                    "tesla_only": types.Schema(
                        type=types.Type.BOOLEAN,
                        description="Allow stations explicitly marked Tesla-only (default false).",
                    ),
                    "max_results": types.Schema(
                        type=types.Type.INTEGER,
                        description="Maximum ranked results before protected top-rated additions (default 30, max 200).",
                    ),
                },
                required=["latitude", "longitude"],
            ),
        ),
    ]
)


def _geocode(address: str) -> dict:
    try:
        response = httpx.get(f"{API_URL}/api/geo/geocode", params={"query": address, "limit": 1}, timeout=20)
        if response.status_code >= 400:
            return {"error": response.text}
        results = response.json().get("results", [])
        if not results:
            return {"error": f"No results found for address: {address!r}"}
        result = results[0]
        latitude = result.get("coordinates", {}).get("lat")
        longitude = result.get("coordinates", {}).get("lon")
        if latitude is None or longitude is None:
            return {"error": f"Geocoding returned no coordinates for address: {address!r}"}
        return {
            "latitude": latitude,
            "longitude": longitude,
            "formatted_address": result.get("formatted", address),
        }
    except httpx.HTTPError as e:
        return {"error": f"Geocoding service error: {e}"}


def _route_waypoints(args: dict) -> dict:
    payload = {
        "waypoints": args["waypoints"],
        "mode": args.get("mode", "drive"),
        "details": args.get("details", True),
    }
    try:
        response = httpx.post(f"{API_URL}/api/geo/route", json=payload, timeout=30)
        if response.status_code >= 400:
            return {"error": response.text}
        return response.json()
    except httpx.HTTPError as e:
        return {"error": f"Routing service error: {e}"}


def _find_dining_chargers(args: dict) -> dict:
    try:
        response = httpx.post(
            f"{API_URL}/find-dining-chargers",
            json=args,
            timeout=60,
        )
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as e:
        return {"error": f"Search service error: {e}"}


def main() -> None:
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    if not gemini_key:
        sys.exit("GEMINI_API_KEY is not set. Add it to setup.env and restart.")

    geoapify_key = os.getenv("GEOAPIFY_API_KEY", "")
    if not geoapify_key:
        sys.exit("GEOAPIFY_API_KEY is not set. Add it to setup.env and restart.")

    client = genai.Client(api_key=gemini_key)
    system_instruction = _INSTRUCTIONS_PATH.read_text()
    chat = client.chats.create(
        model=GEMINI_MODEL,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=[_TOOLS],
        ),
    )

    print(f"Gemini EV dining agent ({GEMINI_MODEL}). Ask about EV chargers and nearby restaurants.")
    print("Type 'quit' to exit.\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not user_input:
            continue
        if user_input.lower() in {"quit", "exit"}:
            break

        try:
            response = chat.send_message(user_input)

            # Handle function calls — loop until Gemini returns a text response
            while True:
                fc_part = next(
                    (p for p in response.candidates[0].content.parts if p.function_call),
                    None,
                )
                if fc_part is None:
                    break

                fc = fc_part.function_call
                args = dict(fc.args)

                if fc.name == "geocode_address":
                    print(f"  [→ geocode_address({json.dumps(args)})]")
                    result = _geocode(args["address"])
                elif fc.name == "route_waypoints":
                    print(f"  [→ route_waypoints({json.dumps(args)})]")
                    result = _route_waypoints(args)
                elif fc.name == "find_dining_chargers":
                    print(f"  [→ find_dining_chargers({json.dumps(args)})]")
                    result = _find_dining_chargers(args)
                else:
                    result = {"error": f"Unknown tool requested: {fc.name}"}

                response = chat.send_message(
                    types.Part.from_function_response(name=fc.name, response=result)
                )

            _print_response(response.text)
        except Exception as e:
            print(f"  [!] Error: {e}\n")


if __name__ == "__main__":
    main()
