import math

# --- Constants ---
EARTH_RADIUS_IN_METERS = 6372797.560856

MIN_LATITUDE = -85.05112878
MAX_LATITUDE = 85.05112878
MIN_LONGITUDE = -180.0
MAX_LONGITUDE = 180.0
LATITUDE_RANGE = MAX_LATITUDE - MIN_LATITUDE
LONGITUDE_RANGE = MAX_LONGITUDE - MIN_LONGITUDE

EARTH_RADIUS = {
    "m": EARTH_RADIUS_IN_METERS,
    "km": 6372.797560856,
    "mi": 3959.87424911,
    "ft": 20908128.4808,
}


# --- Helper Functions ---

def deg_rad(deg: float) -> float:
    """Convert degrees to radians."""
    return deg * math.pi / 180.0


def geohashGetLatDistance(lat1d: float, lat2d: float) -> float:
    """Compute north–south distance (latitude difference only)."""
    return EARTH_RADIUS_IN_METERS * abs(deg_rad(lat2d) - deg_rad(lat1d))


def haversine_distance(lon1d: float, lat1d: float, lon2d: float, lat2d: float) -> float:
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


def convert_distance(meters: float, unit: str) -> float:
    """Convert distance from meters to the specified unit."""
    unit = unit.lower()
    if unit not in EARTH_RADIUS:
        raise ValueError(f"Unsupported unit: {unit}")

    return meters / (EARTH_RADIUS[unit] / EARTH_RADIUS["m"])


# --- Bit Interleaving (Z-order curve) ---

def spread_int32_to_int64(v: int) -> int:
    """Spread the bits of a 32-bit integer so that there are 0 bits between each of the original bits."""
    v = v & 0xFFFFFFFF
    v = (v | (v << 16)) & 0x0000FFFF0000FFFF
    v = (v | (v << 8)) & 0x00FF00FF00FF00FF
    v = (v | (v << 4)) & 0x0F0F0F0F0F0F0F0F
    v = (v | (v << 2)) & 0x3333333333333333
    v = (v | (v << 1)) & 0x5555555555555555
    return v


def interleave(x: int, y: int) -> int:
    """Interleave two 32-bit integers into one 64-bit integer."""
    x = spread_int32_to_int64(x)
    y = spread_int32_to_int64(y)
    return x | (y << 1)


def compact_int64_to_int32(v: int) -> int:
    """Reverse of spread_int32_to_int64 — compact bits."""
    v = v & 0x5555555555555555
    v = (v | (v >> 1)) & 0x3333333333333333
    v = (v | (v >> 2)) & 0x0F0F0F0F0F0F0F0F
    v = (v | (v >> 4)) & 0x00FF00FF00FF00FF
    v = (v | (v >> 8)) & 0x0000FFFF0000FFFF
    v = (v | (v >> 16)) & 0x00000000FFFFFFFF
    return v


# --- Geohash Encode/Decode ---

def geohash_encode_to_int(latitude: float, longitude: float) -> int:
    """Encode latitude and longitude into a 52-bit geohash integer (Redis compatible)."""
    power_26 = 1 << 26
    normalized_latitude = power_26 * (latitude - MIN_LATITUDE) / LATITUDE_RANGE
    normalized_longitude = power_26 * (longitude - MIN_LONGITUDE) / LONGITUDE_RANGE

    lat_int = int(math.floor(normalized_latitude))
    lon_int = int(math.floor(normalized_longitude))

    # Redis uses (lon, lat) order for interleave
    return interleave(lon_int, lat_int)


def convert_grid_numbers_to_coordinates(grid_latitude_number: int, grid_longitude_number: int) -> tuple[float, float]:
    """Convert back from integer grid numbers to coordinate midpoints."""
    power_26 = 1 << 26
    grid_latitude_min = MIN_LATITUDE + LATITUDE_RANGE * (grid_latitude_number / power_26)
    grid_latitude_max = MIN_LATITUDE + LATITUDE_RANGE * ((grid_latitude_number + 1) / power_26)
    grid_longitude_min = MIN_LONGITUDE + LONGITUDE_RANGE * (grid_longitude_number / power_26)
    grid_longitude_max = MIN_LONGITUDE + LONGITUDE_RANGE * ((grid_longitude_number + 1) / power_26)

    latitude = (grid_latitude_min + grid_latitude_max) / 2
    longitude = (grid_longitude_min + grid_longitude_max) / 2
    return (longitude, latitude)


def geohash_decode_to_long_lat(geo_code: int) -> tuple[float, float]:
    """Decode a 52-bit geohash integer into (longitude, latitude)."""
    x = geo_code & 0x5555555555555555  # longitude bits (even positions)
    y = (geo_code >> 1) & 0x5555555555555555  # latitude bits (odd positions)

    grid_longitude_number = compact_int64_to_int32(x)
    grid_latitude_number = compact_int64_to_int32(y)

    return convert_grid_numbers_to_coordinates(
        grid_latitude_number, grid_longitude_number
    )
