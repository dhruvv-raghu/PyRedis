import math

EARTH_RADIUS = {
    "m": 6371000,
    "km": 6371,
    "mi": 3958.756,
    "ft": 20902231,
}


def haversine_distance(lon1, lat1, lon2, lat2):
    lon1, lat1, lon2, lat2 = map(math.radians, [lon1, lat1, lon2, lat2])

    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))

    r = EARTH_RADIUS["m"]
    return c * r


def convert_distance(meters, unit):
    unit = unit.lower()
    if unit not in EARTH_RADIUS:
        raise ValueError(f"Unsupported unit: {unit}")

    return meters / (EARTH_RADIUS[unit] / EARTH_RADIUS["m"])