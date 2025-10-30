import math


# Use the exact radius from the sample code
EARTH_RADIUS_IN_METERS = 6372797.560856

# Constants for the new Geohash logic
MIN_LATITUDE = -85.05112878
MAX_LATITUDE = 85.05112878
MIN_LONGITUDE = -180.0
MAX_LONGITUDE = 180.0
LATITUDE_RANGE = MAX_LATITUDE - MIN_LATITUDE
LONGITUDE_RANGE = MAX_LONGITUDE - MIN_LONGITUDE

# Earth radius dictionary, updated with the precise meter value
EARTH_RADIUS = {
    "m": EARTH_RADIUS_IN_METERS,
    "km": 6372.797560856,
    "mi": 3959.87424911,
    "ft": 20908128.4808,
}


def deg_rad(deg: float) -> float:
    return deg * math.pi / 180.0


def geohashGetLatDistance(lat1d: float, lat2d: float) -> float:
    return EARTH_RADIUS_IN_METERS * abs(deg_rad(lat2d) - deg_rad(lat1d))


def haversine_distance(lon1d: float, lat1d: float, lon2d: float, lat2d: float) -> float:
    lon1r = deg_rad(lon1d)
    lon2r = deg_rad(lon2d)
    v = math.sin((lon2r - lon1r) / 2.0)

    if (v == 0.0):
        return geohashGetLatDistance(lat1d, lat2d)

    lat1r = deg_rad(lat1d)
    lat2r = deg_rad(lat2d)
    u = math.sin((lat2r - lat1r) / 2.0)
    a = u * u + math.cos(lat1r) * math.cos(lat2r) * v * v
    return 2.0 * EARTH_RADIUS_IN_METERS * math.asin(math.sqrt(a))


def convert_distance(meters: float, unit: str) -> float:
    unit = unit.lower()
    if unit not in EARTH_RADIUS:
        raise ValueError(f"Unsupported unit: {unit}")

    return meters / (EARTH_RADIUS[unit] / EARTH_RADIUS["m"])


def spread_int32_to_int64(v: int) -> int:
    v = v & 0xFFFFFFFF
    v = (v | (v << 16)) & 0x0000FFFF0000FFFF
    v = (v | (v << 8)) & 0x00FF00FF00FF00FF
    v = (v | (v << 4)) & 0x0F0F0F0F0F0F0F0F
    v = (v | (v << 2)) & 0x3333333333333333
    v = (v | (v << 1)) & 0x5555555555555555
    return v


def interleave(x: int, y: int) -> int:
    x = spread_int32_to_int64(x)
    y = spread_int32_to_int64(y)
    return x | (y << 1)


def geohash_encode_to_int(latitude: float, longitude: float) -> int:
    power_26 = 1 << 26
    normalized_latitude = power_26 * (latitude - MIN_LATITUDE) / LATITUDE_RANGE
    normalized_longitude = power_26 * (longitude - MIN_LONGITUDE) / LONGITUDE_RANGE

    lat_int = int(math.floor(normalized_latitude))
    lon_int = int(math.floor(normalized_longitude))

    return interleave(lat_int, lon_int)


def compact_int64_to_int32(v: int) -> int:
    v = v & 0x5555555555555555
    v = (v | (v >> 1)) & 0x3333333333333333
    v = (v | (v >> 2)) & 0x0F0F0F0F0F0F0F0F
    v = (v | (v >> 4)) & 0x00FF00FF00FF00FF
    v = (v | (v >> 8)) & 0x0000FFFF0000FFFF
    v = (v | (v >> 16)) & 0x00000000FFFFFFFF
    return v


def convert_grid_numbers_to_coordinates(grid_latitude_number: int, grid_longitude_number: int) -> tuple[float, float]:
    power_26 = 1 << 26
    grid_latitude_min = MIN_LATITUDE + LATITUDE_RANGE * (grid_latitude_number / power_26)
    grid_latitude_max = MIN_LATITUDE + LATITUDE_RANGE * (
            (grid_latitude_number + 1) / power_26
    )
    grid_longitude_min = MIN_LONGITUDE + LONGITUDE_RANGE * (
            grid_longitude_number / power_26
    )
    grid_longitude_max = MIN_LONGITUDE + LONGITUDE_RANGE * (
            (grid_longitude_number + 1) / power_26
    )

    latitude = (grid_latitude_min + grid_latitude_max) / 2
    longitude = (grid_longitude_min + grid_longitude_max) / 2
    return (longitude, latitude)


def geohash_decode_to_long_lat(geo_code: int) -> tuple[float, float]:
    x = geo_code & 0x5555555555555555
    y = (geo_code >> 1) & 0x5555555555555555

    grid_latitude_number = compact_int64_to_int32(x)
    grid_longitude_number = compact_int64_to_int32(y)

    return convert_grid_numbers_to_coordinates(
        grid_latitude_number, grid_longitude_number
    )