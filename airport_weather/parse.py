"""Turns the raw dictionary from the service into a small object."""

from dataclasses import dataclass


@dataclass
class Weather:
    icao: str
    name: str  # None if missing
    temperature_c: float  # None if missing
    dew_point_c: float  # None if missing
    wind_direction: int  # degrees, the word "VRB" when variable, None if missing
    wind_speed_kt: int  # None if missing
    wind_gust_kt: int  # None when there are no gusts
    visibility_miles: float  # None if missing
    visibility_is_minimum: bool  # True when the service sent "10+", meaning "at least"
    clouds: list  # empty list when the sky is clear, None if missing


def parse_metar(data):
    # The service leaves a key out when it has no value (no "wgst" without gusts),
    # so every reading is read with .get and a missing one becomes None.
    # Visibility is a number (4.35) or a string ("10+"), in statute miles.
    visibility_miles = None
    visibility_is_minimum = False
    visibility = data.get("visib")
    if visibility is not None:
        visibility = str(visibility)
        visibility_is_minimum = visibility.endswith("+")
        visibility_miles = float(visibility.replace("+", ""))

    return Weather(
        icao=data["icaoId"],
        name=data.get("name"),
        temperature_c=data.get("temp"),
        dew_point_c=data.get("dewp"),
        wind_direction=data.get("wdir"),
        wind_speed_kt=data.get("wspd"),
        wind_gust_kt=data.get("wgst"),
        visibility_miles=visibility_miles,
        visibility_is_minimum=visibility_is_minimum,
        clouds=data.get("clouds"),
    )
