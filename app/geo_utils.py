import math

# Use the exact radius from the C code
EARTH_RADIUS_IN_METERS = 6372797.560856

# Constants for Geohash encoding/decoding
MIN_LATITUDE = -85.05112878
MAX_LATITUDE = 85.05112878
MIN_LONGITUDE = -180.0
MAX_LONGITUDE = 180.0
LATITUDE_RANGE = MAX_LATITUDE - MIN_LATITUDE
LONGITUDE_RANGE = MAX_LONGITUDE - MIN_LONGITUDE

# Earth radius dictionary, updated with the precise meter value
EARTH_RADIUS = {
    "m": EARTH_RADIUS_IN_METERS,
    "km": EARTH_RADIUS_IN_METERS / 1000.0,
    "mi": EARTH_RADIUS_IN_METERS / 1609.344,
    "ft": EARTH_RADIUS_IN_METERS * 3.28084,
}


# --- Direct Translation of C Code Logic ---

def deg_rad(deg):
    """Convert degrees to radians."""
    return deg * math.pi / 180.0


def geohashGetLatDistance(lat1d, lat2d):
    """Compute north–south distance (latitude difference only)."""
    return EARTH_RADIUS_IN_METERS * abs(deg_rad(lat2d) - deg_rad(lat1d))


def haversine_distance(lon1d, lat1d, lon2d, lat2d):
    """Compute great-circle distance between two coordinates."""
    lon1r = deg_rad(lon1d)
    lon2r = deg_rad(lon2d)
    v = math.sin((lon2r - lon1r) / 2.0)

    # Optimization: if longitude difference is 0, use latitude-only distance
    if v == 0.0:
        return geohashGetLatDistance(lat1d, lat2d)

    lat1r = deg_rad(lat1d)
    lat2r = deg_rad(lat2d)
    u = math.sin((lat2r - lat1r) / 2.0)
    a = u * u + math.cos(lat1r) * math.cos(lat2r) * v * v
    return 2.0 * EARTH_RADIUS_IN_METERS * math.asin(math.sqrt(a))


# --- End of Direct Translation ---

def convert_distance(meters, unit):
    """Converts distance from meters to the specified unit."""
    unit = unit.lower()
    if unit not in EARTH_RADIUS:
        raise ValueError(f"Unsupported unit: {unit}")

    # We use pre-calculated ratios for better precision
    return meters * (EARTH_RADIUS["m"] / EARTH_RADIUS[unit])


# --- Geohash Bit-Twiddling Functions (from your other sample) ---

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
    y_shifted = y << 1
    return x | y_shifted


def geohash_encode_to_int(latitude: float, longitude: float) -> int:
    power_26 = 1 << 26
    normalized_latitude = power_26 * (latitude - MIN_LATITUDE) / LATITUDE_RANGE
    normalized_longitude = power_26 * (longitude - MIN_LONGITUDE) / LONGITUDE_RANGE

    lat_int = int(normalized_latitude)
    lon_int = int(normalized_longitude)

    return interleave(lat_int, lon_int)


def compact_int64_to_int32(v: int) -> int:
    v = v & 0x5555555555555555
    v = (v | (v >> 1)) & 0x3333333333333333
    v = (v | (v >> 2)) & 0x0F0F0F0F0F0F0F0F
    v = (v | (v >> 4)) & 0x00FF00FF00FF00FF
    v = (v | (v >> 8)) & 0x0000FFFF0000FFFF
    v = (v | (v >> 16)) & 0x00000000FFFFFFFF
    return v


def convert_grid_numbers_to_coordinates(grid_latitude_number, grid_longitude_number):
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
    y = geo_code >> 1
    x = geo_code

    grid_latitude_number = compact_int64_to_int32(x)
    grid_longitude_number = compact_int64_to_int32(y)

    return convert_grid_numbers_to_coordinates(
        grid_latitude_number, grid_longitude_number
    )