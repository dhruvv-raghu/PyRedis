import math
from app.geo_utils import haversine_distance, geohash_encode_to_int, geohash_decode_to_long_lat



class RedisSortedSet:
    def __init__(self):
        self.data = {}
        self.geo_data = {}

    def zadd(self, score, member):
        try:
            score_float = float(score)
            if math.isnan(score_float) or math.isinf(score_float):
                raise ValueError
        except ValueError:
            raise ValueError("score is not a valid float")

        is_new = member not in self.data
        self.data[member] = score_float
        return 1 if is_new else 0

    def _get_sorted_items(self):
        return sorted(self.data.items(), key=lambda item: (item[1], item[0]))

    def zrange(self, start, stop):
        sorted_items = self._get_sorted_items()

        py_start = start
        py_stop = None

        if stop == -1:
            py_stop = None
        else:
            py_stop = stop + 1

        sliced_items = sorted_items[py_start:py_stop]
        return [(member, score) for member, score in sliced_items]

    def zrank(self, member):
        if member not in self.data:
            return None

        sorted_items = self._get_sorted_items()
        for i, (m, s) in enumerate(sorted_items):
            if m == member:
                return i
        return None

    def zcard(self):
        return len(self.data)

    def zscore(self, member):
        return self.data.get(member)

    def zrem(self, members_to_remove):
        removed_count = 0
        for member in members_to_remove:
            if member in self.data:
                del self.data[member]
                removed_count += 1
        return removed_count

    def geoadd(self, longitude, latitude, member):
        try:
            long_f = float(longitude)
            lat_f = float(latitude)
        except ValueError:
            raise ValueError("longitude or latitude is not a float")

        if not (-180 <= long_f <= 180):
            raise ValueError("invalid longitude")
        if not (-85.05112878 <= lat_f <= 85.05112878):
            raise ValueError("invalid latitude")

        is_new = member not in self.geo_data
        self.geo_data[member] = (long_f, lat_f)

        geohash_score = geohash_encode_to_int(lat_f, long_f)
        self.data[member] = float(geohash_score)

        return 1 if is_new else 0

    def geopos(self, member):
        score = self.zscore(member)
        if score is not None:
            try:
                geohash_int = int(score)
                return geohash_decode_to_long_lat(geohash_int)
            except (ValueError, TypeError):
                return None

        return None

    def geodist(self, member1, member2, unit):
        pos1 = self.geopos(member1)
        pos2 = self.geopos(member2)

        if pos1 is None or pos2 is None:
            return None

        lon1, lat1 = pos1
        lon2, lat2 = pos2

        meters = haversine_distance(lon1, lat1, lon2, lat2)

        if unit.lower() == "m":
            return meters

        from app.geo_utils import convert_distance
        return convert_distance(meters, unit)

    def geosearch(self, center_lon, center_lat, radius, unit):
        results = []
        radius_meters = 0

        from app.geo_utils import convert_distance, EARTH_RADIUS
        if unit.lower() != "m":
            radius_meters = radius * (EARTH_RADIUS[unit.lower()] / EARTH_RADIUS["m"])
        else:
            radius_meters = radius

        # O(N) scan. This is inefficient but simple.
        # We must use geopos() to get the *decoded* (lossy) coords
        for member in self.data:
            pos = self.geopos(member)
            if pos is None:
                continue  # Should not happen if data is consistent

            lon, lat = pos
            dist_meters = haversine_distance(center_lon, center_lat, lon, lat)

            if dist_meters <= radius_meters:
                results.append((member, dist_meters))

        return results