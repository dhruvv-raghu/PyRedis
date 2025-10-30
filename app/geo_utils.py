import math

# Constants
MIN_LATITUDE = -85.05112878
MAX_LATITUDE = 85.05112878
MIN_LONGITUDE = -180.0
MAX_LONGITUDE = 180.0
LATITUDE_RANGE = MAX_LATITUDE - MIN_LATITUDE
LONGITUDE_RANGE = MAX_LONGITUDE - MIN_LONGITUDE
EARTH_RADIUS_IN_METERS = 6372797.560856


def deg_rad(deg):
    """Convert degrees to radians."""
    return deg * math.pi / 180.0


def spread_int32_to_int64(v):
    """Spread 32-bit integer to 64-bit with interleaved zeros."""
    v = v & 0xFFFFFFFF
    v = (v | (v << 16)) & 0x0000FFFF0000FFFF
    v = (v | (v << 8)) & 0x00FF00FF00FF00FF
    v = (v | (v << 4)) & 0x0F0F0F0F0F0F0F0F
    v = (v | (v << 2)) & 0x3333333333333333
    v = (v | (v << 1)) & 0x5555555555555555
    return v


def interleave(x, y):
    """Interleave bits of x and y."""
    x = spread_int32_to_int64(x)
    y = spread_int32_to_int64(y)
    return x | (y << 1)


def encode(latitude, longitude):
    """Encode latitude and longitude to geohash integer."""
    power_26 = 1 << 26
    normalized_latitude = power_26 * (latitude - MIN_LATITUDE) / LATITUDE_RANGE
    normalized_longitude = power_26 * (longitude - MIN_LONGITUDE) / LONGITUDE_RANGE
    lat_int = int(math.floor(normalized_latitude))
    lon_int = int(math.floor(normalized_longitude))
    return interleave(lat_int, lon_int)


def compact_int64_to_int32(v):
    """Compact 64-bit interleaved integer back to 32-bit."""
    v = v & 0x5555555555555555
    v = (v | (v >> 1)) & 0x3333333333333333
    v = (v | (v >> 2)) & 0x0F0F0F0F0F0F0F0F
    v = (v | (v >> 4)) & 0x00FF00FF00FF00FF
    v = (v | (v >> 8)) & 0x0000FFFF0000FFFF
    v = (v | (v >> 16)) & 0x00000000FFFFFFFF
    return v


def convert_grid_numbers_to_coordinates(grid_latitude_number, grid_longitude_number):
    """Convert grid numbers to coordinates (center of grid cell)."""
    power_26 = float(1 << 26)

    # Compute center directly for maximum precision
    latitude = MIN_LATITUDE + LATITUDE_RANGE * ((grid_latitude_number + 0.5) / power_26)
    longitude = MIN_LONGITUDE + LONGITUDE_RANGE * ((grid_longitude_number + 0.5) / power_26)

    return (longitude, latitude)


def decode(geo_code):
    """Decode geohash integer to (longitude, latitude)."""
    x = geo_code & 0x5555555555555555
    y = (geo_code >> 1) & 0x5555555555555555

    grid_latitude_number = compact_int64_to_int32(x)
    grid_longitude_number = compact_int64_to_int32(y)

    return convert_grid_numbers_to_coordinates(grid_latitude_number, grid_longitude_number)


def geohashGetLatDistance(lat1d, lat2d):
    """Compute north-south distance (latitude difference only)."""
    return EARTH_RADIUS_IN_METERS * abs(deg_rad(lat2d) - deg_rad(lat1d))


def geohashGetDistance(lon1d, lat1d, lon2d, lat2d):
    """Compute great-circle distance between two coordinates using Haversine formula."""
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