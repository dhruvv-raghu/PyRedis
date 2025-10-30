import math


class RedisSortedSet:

    def __init__(self):
        # self.data maps {member: score}
        self.data = {}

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