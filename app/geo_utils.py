import math

EARTH_RADIUS = {
    "m": 6372797.560856,
    "km": 6372.797560856,
    "mi": 3959.87424911,
    "ft": 20908128.4808,
}

GEO_LONGITUDE_RANGE = (-180.0, 180.0)
GEO_LATITUDE_RANGE = (-85.05112878, 85.05112878)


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


def geohash_encode_to_int(longitude, latitude, bit_depth=52):
    geohash_int = 0
    lat_range = list(GEO_LATITUDE_RANGE)
    lon_range = list(GEO_LONGITUDE_RANGE)

    for i in range(bit_depth):
        if i % 2 == 0:
            mid = (lon_range[0] + lon_range[1]) / 2.0
            if longitude > mid:
                geohash_int = (geohash_int << 1) | 1
                lon_range[0] = mid
            else:
                geohash_int = (geohash_int << 1) | 0
                lon_range[1] = mid
        else:
            mid = (lat_range[0] + lat_range[1]) / 2.0
            if latitude > mid:
                geohash_int = (geohash_int << 1) | 1
                lat_range[0] = mid
            else:
                geohash_int = (geohash_int << 1) | 0
                lat_range[1] = mid

    return geohash_int


def geohash_decode_to_long_lat(geohash_int, bit_depth=52):
    lat_range = list(GEO_LATITUDE_RANGE)
    lon_range = list(GEO_LONGITUDE_RANGE)

    for i in range(bit_depth):
        bit = (geohash_int >> (bit_depth - 1 - i)) & 1

        if i % 2 == 0:
            mid = (lon_range[0] + lon_range[1]) / 2
            if bit == 1:
                lon_range[0] = mid
            else:
                lon_range[1] = mid
        else:
            mid = (lat_range[0] + lat_range[1]) / 2
            if bit == 1:
                lat_range[0] = mid
            else:
                lat_range[1] = mid

    final_lon = (lon_range[0] + lon_range[1]) / 2
    final_lat = (lat_range[0] + lat_range[1]) / 2

    return final_lon, final_lat