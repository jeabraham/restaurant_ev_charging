from __future__ import annotations

import re
from typing import Any

CCS_TYPE_IDS = {32: "CCS1", 33: "CCS2", 1040: "CCS2"}
NACS_TYPE_IDS = {27, 30}
L2_TYPE_IDS = {1, 25, 1036}  # J1772 (North America) and IEC 62196 Type 2 (Mennekes)
FAST_CHARGE_MIN_KW = 50
L2_MIN_KW = 3.0  # Standard 16 A / 240 V Level 2 chargers deliver 3.3–3.7 kW; Level 1 (120 V) is ~1.4 kW

TESLA_ONLY_PATTERN = re.compile(r"(?:tesla[-\s]?only|only tesla|tesla vehicles only)", re.IGNORECASE)
NON_TESLA_PATTERN = re.compile(
    r"(?:non[-\s]?tesla|all ev|ccs|open to all)",
    re.IGNORECASE,
)


def normalize_connector(
    connection: dict[str, Any],
    requested_ccs: bool,
    requested_nacs: bool,
    requested_l2: bool = False,
    connector_standards: list[str] | None = None,
) -> dict[str, Any] | None:
    connection_type = connection.get("ConnectionType") or {}
    title = str(connection_type.get("Title") or "")
    type_id = connection_type.get("ID")
    power_kw = connection.get("PowerKW")

    if power_kw is None or power_kw < L2_MIN_KW:
        return None

    title_lower = title.lower()
    if type_id == 31 or "battery swap" in title_lower:
        return None
    is_fast = power_kw >= FAST_CHARGE_MIN_KW
    standards = set(connector_standards) if connector_standards is not None else None
    ccs_standard = CCS_TYPE_IDS.get(type_id)
    if not ccs_standard and ("ccs" in title_lower or "combo" in title_lower):
        if re.search(r"(?:ccs|combo)[\s\-]*(?:type\s*)?1\b|type\s*1", title_lower):
            ccs_standard = "CCS1"
        elif re.search(r"(?:ccs|combo)[\s\-]*(?:type\s*)?2\b|type\s*2", title_lower):
            ccs_standard = "CCS2"
        else:
            ccs_standard = "UNKNOWN"

    is_tesla_connector = (
        "nacs" in title_lower or "j3400" in title_lower
        or ((type_id in NACS_TYPE_IDS or "tesla" in title_lower) and "type 2" not in title_lower)
    )

    if is_fast:
        if ccs_standard:
            if (
                (standards is None and requested_ccs)
                or (standards is not None and (
                    ccs_standard in standards
                    or (ccs_standard == "UNKNOWN" and bool(standards & {"CCS1", "CCS2"}))
                ))
            ):
                return {"type": "CCS", "standard": ccs_standard, "level": "DC_FAST", "power_kw": power_kw}
            return None

        if ((standards is None and requested_nacs) or (standards is not None and "NACS" in standards)) and is_tesla_connector:
            standard = "NACS" if "nacs" in title_lower or "j3400" in title_lower else "UNKNOWN"
            return {"type": "NACS", "standard": standard, "level": "DC_FAST", "power_kw": power_kw}

    if not ccs_standard and (type_id in L2_TYPE_IDS or "j1772" in title_lower or "type 2" in title_lower):
        standard = "J1772" if (type_id == 1 or "j1772" in title_lower) else "TYPE2"
        if (standards is None and requested_l2) or (standards is not None and standard in standards):
            return {"type": "J1772" if standard == "J1772" else "Type2", "standard": standard, "level": "L2", "power_kw": power_kw}

    # NACS connectors below fast-charge speed (e.g. Tesla Destination Chargers at 16–48 kW).
    # Legacy NACS searches require l2=True for destination chargers.
    if not is_fast and ((standards is None and requested_l2 and requested_nacs) or (standards is not None and "NACS" in standards)) and is_tesla_connector:
        standard = "NACS" if "nacs" in title_lower or "j3400" in title_lower else "UNKNOWN"
        return {"type": "NACS", "standard": standard, "level": "L2", "power_kw": power_kw}

    if not type_id and not title:
        return {"type": "UNKNOWN", "standard": "UNKNOWN", "level": "DC_FAST" if is_fast else "L2", "power_kw": power_kw}

    return None


def charger_speed_label(power_kw: float | int | None) -> str:
    """Classify a charger by its maximum power.

    Returns "DC_FAST" (>= FAST_CHARGE_MIN_KW), "L2" (>= L2_MIN_KW), or "UNKNOWN"
    (e.g. Google Places fallback chargers where power data is unavailable).
    """
    if power_kw is None:
        return "UNKNOWN"
    if power_kw >= FAST_CHARGE_MIN_KW:
        return "DC_FAST"
    if power_kw >= L2_MIN_KW:
        return "L2"
    return "UNKNOWN"


def is_fast_food_category(place: dict[str, Any]) -> bool:
    """True when a place's categories mark it as fast food.

    Uses the Geoapify/Google-shaped ``catering.fast_food`` category so tiering works
    even when no review provider (which sets ``reviews.is_fast_food``) is configured.
    """
    properties = place.get("properties") or {}
    categories = properties.get("categories") or []
    return any(str(category).startswith("catering.fast_food") for category in categories)


def station_is_explicitly_non_operational(station: dict[str, Any]) -> bool:
    status = station.get("StatusType") or {}
    is_operational = status.get("IsOperational")
    return is_operational is False


def station_status_value(station: dict[str, Any]) -> str:
    status = station.get("StatusType") or {}
    title = status.get("Title")
    if title:
        return str(title)

    is_operational = status.get("IsOperational")
    if is_operational is True:
        return "Operational"
    if is_operational is False:
        return "NonOperational"
    return "Unknown"


def detect_tesla_restriction(station: dict[str, Any]) -> tuple[bool, bool]:
    usage_title = str((station.get("UsageType") or {}).get("Title") or "")
    general_comments = str(station.get("GeneralComments") or "")
    access_comments = str((station.get("AddressInfo") or {}).get("AccessComments") or "")
    searchable_text = " ".join([usage_title, general_comments, access_comments])

    explicit_tesla_only = bool(TESLA_ONLY_PATTERN.search(searchable_text))
    explicit_non_tesla_access = bool(NON_TESLA_PATTERN.search(searchable_text))

    return explicit_tesla_only, explicit_non_tesla_access


def dedupe_geoapify_place_key(place: dict[str, Any]) -> str:
    properties = place.get("properties") or {}
    place_id = properties.get("place_id")
    if place_id:
        return f"id:{place_id}"

    name = (properties.get("name") or "").strip().lower()
    address = (properties.get("formatted") or properties.get("address_line1") or "").strip().lower()
    lat = properties.get("lat")
    lon = properties.get("lon")
    return f"fallback:{name}|{address}|{round(float(lat), 6)}|{round(float(lon), 6)}"


def is_valid_website(url: str | None) -> bool:
    if not url or not isinstance(url, str):
        return False
    lowered = url.lower()
    return lowered.startswith("http://") or lowered.startswith("https://")


GOOGLE_FOOD_TYPES: dict[str, str] = {
    "restaurant": "catering.restaurant",
    "cafe": "catering.cafe",
    "bar": "catering.bar",
    "bakery": "catering.bakery",
    "meal_takeaway": "catering.fast_food",
    "meal_delivery": "catering.fast_food",
    "fast_food_restaurant": "catering.fast_food",
}


def google_place_to_geoapify_shape(place: dict[str, Any]) -> dict[str, Any]:
    """Convert a Google Places Nearby Search result to the Geoapify feature shape.

    The returned dict has the same {"properties": {...}} structure expected by
    is_qualifying_place(), dedupe_geoapify_place_key(), and the restaurant processing loop.
    Google `types` are mapped to synthetic `catering.*` categories so the existing
    catering filter works unchanged.

    Nearby Search also returns rating, review count, business status and types (see
    ``_NEARBY_FOOD_FIELDS``).  These are carried through under ``google_*`` keys so the
    search pipeline can rank on the real rating without spending a second API call —
    previously they were dropped here, and a highly-rated restaurant that fell outside
    the bounded review-enrichment subset was ranked as if it were unrated.
    """
    loc = (place.get("geometry") or {}).get("location") or {}
    types = place.get("types") or []
    categories = [GOOGLE_FOOD_TYPES[t] for t in types if t in GOOGLE_FOOD_TYPES]
    rating = place.get("rating")
    return {
        "properties": {
            "place_id": place.get("place_id"),
            # Genuine Google place_id, kept under a Google-specific key so the search
            # pipeline can build a query_place_id Maps link (Geoapify's place_id is not
            # a Google id and must not be used for that).
            "google_place_id": place.get("place_id"),
            "name": place.get("name"),
            "formatted": place.get("vicinity"),
            "lat": loc.get("lat"),
            "lon": loc.get("lng"),  # Google uses "lng", Geoapify uses "lon"
            "categories": categories,
            "website": None,        # Not available from Nearby Search
            "city": None,
            "state": None,
            "country": None,
            # Search-time review data.  ``google_rating`` stays None when Google has no
            # rating for the place, so an unrated business is never mistaken for a 0.0.
            "google_rating": float(rating) if isinstance(rating, (int, float)) else None,
            "google_user_ratings_total": int(place.get("user_ratings_total") or 0),
            "google_business_status": place.get("business_status"),
            "google_types": list(types),
        }
    }


def is_qualifying_place(place: dict[str, Any]) -> bool:
    properties = place.get("properties") or {}
    name = properties.get("name")
    if not isinstance(name, str) or not name.strip():
        return False

    if properties.get("lat") is None or properties.get("lon") is None:
        return False

    categories = properties.get("categories") or []
    return any(str(category).startswith("catering") for category in categories)
