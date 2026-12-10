"""Turns a Weather object into plain English. Units: knots, km, Celsius, feet."""

COMPASS_POINTS = [
    "north", "north-northeast", "northeast", "east-northeast",
    "east", "east-southeast", "southeast", "south-southeast",
    "south", "south-southwest", "southwest", "west-southwest",
    "west", "west-northwest", "northwest", "north-northwest",
]

CLOUD_NAMES = {
    "FEW": "Few clouds",
    "SCT": "Scattered cloud",
    "BKN": "Broken cloud",
    "OVC": "Overcast",
}

# Codes that mean "no cloud". The service normally sends an empty list for these.
CLEAR_SKY_CODES = ["CLR", "SKC", "NSC", "NCD", "CAVOK"]

KM_PER_MILE = 1.609344


def compass_name(degrees):
    # Each point covers 22.5 degrees. The % 16 makes 360 come back round to north.
    number = round(degrees / 22.5) % 16
    return COMPASS_POINTS[number]


def describe_wind(weather):
    speed = weather.wind_speed_kt

    if speed is None:
        return "Wind not reported."

    if speed == 0:
        return "Wind calm."

    if weather.wind_direction == "VRB":
        text = f"Wind variable at {speed} knots"
    elif weather.wind_direction is None:
        text = f"Wind at {speed} knots"
    else:
        direction = compass_name(weather.wind_direction)
        text = f"Wind from the {direction} at {speed} knots"

    if weather.wind_gust_kt:
        text = text + f", gusting {weather.wind_gust_kt}"
    return text + "."


def describe_temperature(weather):
    if weather.temperature_c is None:
        return "Temperature not reported."

    text = f"Temperature {round(weather.temperature_c)} C"
    if weather.dew_point_c is not None:
        text = text + f", dew point {round(weather.dew_point_c)} C"
    return text + "."


def describe_visibility(weather):
    if weather.visibility_miles is None:
        return "Visibility not reported."

    km = weather.visibility_miles * KM_PER_MILE

    # Below 5 km the tenths matter, so keep one decimal place there.
    if km >= 5:
        km = round(km)
    else:
        km = round(km, 1)

    text = f"Visibility {km} km"
    if weather.visibility_is_minimum:
        text = text + " or more"
    return text + "."


def describe_clouds(weather):
    if weather.clouds is None:
        return ["No cloud reported."]

    # The service sends an empty list when the sky is clear.
    if len(weather.clouds) == 0:
        return ["Clear skies."]

    sentences = []
    for layer in weather.clouds:
        if layer["cover"] in CLEAR_SKY_CODES:
            sentences.append("Clear skies.")
            continue
        name = CLOUD_NAMES.get(layer["cover"], f"{layer['cover']} cloud")
        # The service may leave the height out of a layer, as it does for any reading.
        base = layer.get("base")
        if base is None:
            sentences.append(f"{name} (height not reported).")
        else:
            sentences.append(f"{name} at {base:,} ft.")
    return sentences


def describe_report(weather):
    if weather.name:
        heading = f"{weather.name} ({weather.icao})"
    else:
        heading = weather.icao

    lines = [heading]
    lines.append(describe_wind(weather))
    lines.append(describe_temperature(weather))
    lines.append(describe_visibility(weather))
    lines = lines + describe_clouds(weather)
    return "\n".join(lines)
