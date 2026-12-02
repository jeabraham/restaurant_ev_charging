from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic_core import PydanticCustomError


class FindDiningChargersRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    radius_km: float = Field(default=10, gt=0, le=100)
    restaurant_radius_m: int = Field(default=500, gt=0, le=2000)
    preferred_radius_m: int = Field(default=800, gt=0, le=2000)
    nacs: bool = Field(default=True, description="Legacy broad NACS/Tesla filter.")
    ccs: bool = Field(default=True, description="Legacy broad filter for both CCS1 and CCS2, not proof of compatibility.")
    l2: bool = Field(default=False, description="Legacy filter for L2 chargers.")
    connector_standards: list[Literal["CCS1", "CCS2", "NACS", "J1772", "TYPE2"]] | None = Field(
        default=None,
        min_length=1,
        description="Connector standards usable by the vehicle, including any suitable adapters. Overrides nacs, ccs and l2.",
    )
    tesla_only: bool = Field(default=False, description="Allow stations explicitly marked Tesla-only.")
    include_fast_food: bool = True
    max_results: int = Field(default=30, gt=0, le=200)

    @model_validator(mode="after")
    def at_least_one_connector(self) -> "FindDiningChargersRequest":
        if self.connector_standards is None and not self.nacs and not self.ccs and not self.l2:
            raise PydanticCustomError(
                "semantic_error",
                "At least one of 'nacs', 'ccs', or 'l2' must be true.",
            )
        return self


class RouteWaypoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)


class GeoRouteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    waypoints: list[RouteWaypoint] = Field(..., min_length=2)
    mode: str = Field(default="drive", min_length=1, max_length=64)
    details: bool = True

    @model_validator(mode="after")
    def validate_mode(self) -> "GeoRouteRequest":
        allowed_modes = {
            "drive",
            "truck",
            "walk",
            "bicycle",
            "scooter",
            "transit",
            "approximated_transit",
        }
        if self.mode not in allowed_modes:
            raise PydanticCustomError(
                "semantic_error",
                f"Unsupported mode '{self.mode}'.",
            )
        return self
