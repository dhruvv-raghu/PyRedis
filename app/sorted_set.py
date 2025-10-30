import math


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

        is_new = member not in self.geo_data
        self.geo_data[member] = (long_f, lat_f)

        if is_new:
            self.data[member] = 0.0

        return 1 if is_new else 0

    def geopos(self, member):
        return self.geo_data.get(member)