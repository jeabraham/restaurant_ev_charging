from app.services.filtering import (
    charger_speed_label,
    dedupe_geoapify_place_key,
    is_fast_food_category,
    normalize_connector,
)


def test_power_and_connector_filtering():
    ccs_conn = {"PowerKW": 150, "ConnectionType": {"ID": 33, "Title": "CCS Combo"}}
    nacs_conn = {"PowerKW": 250, "ConnectionType": {"ID": 30, "Title": "Tesla"}}
    slow_conn = {"PowerKW": 22, "ConnectionType": {"ID": 33, "Title": "CCS"}}

    assert normalize_connector(ccs_conn, requested_ccs=True, requested_nacs=False) == {
        "type": "CCS",
        "standard": "CCS2",
        "level": "DC_FAST",
        "power_kw": 150,
    }
    assert normalize_connector(nacs_conn, requested_ccs=False, requested_nacs=True) == {
        "type": "NACS",
        "standard": "UNKNOWN",
        "level": "DC_FAST",
        "power_kw": 250,
    }
    # 22 kW CCS is not a DC fast charger and not a recognised L2 type ID — rejected
    assert normalize_connector(slow_conn, requested_ccs=True, requested_nacs=False) is None


def test_l2_connector_filtering():
    j1772_conn = {"PowerKW": 11, "ConnectionType": {"ID": 1, "Title": "J1772"}}
    type2_conn = {"PowerKW": 22, "ConnectionType": {"ID": 25, "Title": "IEC 62196 Type 2"}}
    # Standard 16 A / 240 V Level 2 charger (common in North America, e.g. Blackfalds, AB)
    standard_16a = {"PowerKW": 3.7, "ConnectionType": {"ID": 1, "Title": "J1772"}}
    # True Level 1 (120 V) — below L2_MIN_KW, rejected
    level_1 = {"PowerKW": 1.4, "ConnectionType": {"ID": 1, "Title": "J1772"}}

    assert normalize_connector(j1772_conn, requested_ccs=False, requested_nacs=False, requested_l2=True) == {
        "type": "J1772",
        "standard": "J1772",
        "level": "L2",
        "power_kw": 11,
    }
    assert normalize_connector(type2_conn, requested_ccs=False, requested_nacs=False, requested_l2=True) == {
        "type": "Type2",
        "standard": "TYPE2",
        "level": "L2",
        "power_kw": 22,
    }
    # 3.7 kW J1772 — a real-world standard 16 A Level 2 charger, should be accepted
    assert normalize_connector(standard_16a, requested_ccs=False, requested_nacs=False, requested_l2=True) == {
        "type": "J1772",
        "standard": "J1772",
        "level": "L2",
        "power_kw": 3.7,
    }
    # Level 1 (120 V, ~1.4 kW) — below L2_MIN_KW threshold, rejected
    assert normalize_connector(level_1, requested_ccs=False, requested_nacs=False, requested_l2=True) is None
    # L2 connector but l2 not requested — rejected
    assert normalize_connector(j1772_conn, requested_ccs=False, requested_nacs=False, requested_l2=False) is None


def test_nacs_l2_connector_filtering():
    """Tesla Destination Chargers (NACS, 16–48 kW) qualify as NACS L2 only when BOTH nacs AND l2 are requested."""
    tesla_dest = {"PowerKW": 16, "ConnectionType": {"ID": 30, "Title": "Tesla (Model S/X)"}}
    tesla_dest_48 = {"PowerKW": 48, "ConnectionType": {"ID": 30, "Title": "Tesla (Model S/X)"}}

    # Both nacs and l2 requested — destination charger included
    assert normalize_connector(tesla_dest, requested_ccs=False, requested_nacs=True, requested_l2=True) == {
        "type": "NACS",
        "standard": "UNKNOWN",
        "level": "L2",
        "power_kw": 16,
    }
    assert normalize_connector(tesla_dest_48, requested_ccs=False, requested_nacs=True, requested_l2=True) == {
        "type": "NACS",
        "standard": "UNKNOWN",
        "level": "L2",
        "power_kw": 48,
    }
    # nacs=True but l2=False — user wants fast NACS only, destination charger rejected
    assert normalize_connector(tesla_dest, requested_ccs=False, requested_nacs=True, requested_l2=False) is None
    # nacs not requested — rejected
    assert normalize_connector(tesla_dest, requested_ccs=False, requested_nacs=False, requested_l2=True) is None


def test_explicit_ccs_standards_and_unknowns():
    ccs1 = {"PowerKW": 150, "ConnectionType": {"ID": 32, "Title": "CCS (Type 1)"}}
    ccs2 = {"PowerKW": 150, "ConnectionType": {"ID": 33, "Title": "CCS (Type 2)"}}
    generic = {"PowerKW": 150, "ConnectionType": {"Title": "CCS"}}
    tesla_swap = {"PowerKW": 150, "ConnectionType": {"ID": 31, "Title": "Tesla Battery Swap"}}
    assert normalize_connector(ccs1, True, True, connector_standards=["CCS1", "NACS"])["standard"] == "CCS1"
    assert normalize_connector(ccs2, True, True, connector_standards=["CCS1", "NACS"]) is None
    tesla_ccs2 = {"PowerKW": 150, "ConnectionType": {"ID": 33, "Title": "Tesla CCS (Type 2)"}}
    assert normalize_connector(tesla_ccs2, True, True, connector_standards=["CCS1", "NACS"]) is None
    assert normalize_connector(ccs2, True, True, connector_standards=["CCS1", "CCS2"])["standard"] == "CCS2"
    assert normalize_connector(generic, True, True, connector_standards=["CCS1"])["standard"] == "UNKNOWN"
    assert normalize_connector(tesla_swap, True, True) is None


def test_charger_speed_label():
    assert charger_speed_label(150) == "DC_FAST"
    assert charger_speed_label(50) == "DC_FAST"
    assert charger_speed_label(49.9) == "L2"
    assert charger_speed_label(7) == "L2"
    assert charger_speed_label(3.0) == "L2"
    assert charger_speed_label(1.4) == "UNKNOWN"
    assert charger_speed_label(0) == "UNKNOWN"
    assert charger_speed_label(None) == "UNKNOWN"


def test_is_fast_food_category():
    assert is_fast_food_category({"properties": {"categories": ["catering.fast_food"]}}) is True
    assert (
        is_fast_food_category({"properties": {"categories": ["catering.fast_food.burger"]}})
        is True
    )
    assert is_fast_food_category({"properties": {"categories": ["catering.restaurant"]}}) is False
    assert is_fast_food_category({"properties": {"categories": []}}) is False
    assert is_fast_food_category({"properties": {}}) is False
    assert is_fast_food_category({}) is False


def test_deduplication_key_fallback():
    place = {
        "properties": {
            "name": " Example Cafe ",
            "formatted": "1 Main Street",
            "lat": 51.4668,
            "lon": -109.1549,
        }
    }
    assert dedupe_geoapify_place_key(place) == "fallback:example cafe|1 main street|51.4668|-109.1549"
