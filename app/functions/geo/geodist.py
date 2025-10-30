import app.storage as storage
from ..registry import register_command
from app.sorted_set import RedisSortedSet
from app.geo_utils import EARTH_RADIUS


@register_command('geodist')
def handle_geodist(connection, args):
    if len(args) < 3 or len(args) > 4:
        connection.send(b"-ERR wrong number of arguments for 'geodist' command\r\n")
        return

    key = args[0]
    member1 = args[1]
    member2 = args[2]
    unit = "m"

    if len(args) == 4:
        unit = args[3].lower()
        if unit not in EARTH_RADIUS:
            connection.send(b"-ERR unsupported unit provided. please use m, km, ft, or mi.\r\n")
            return

    with storage.DATA_LOCK:
        entry = storage.get_entry_and_check_type(connection, key, RedisSortedSet)

        if entry is None:
            if key not in storage.DATA_STORE:
                connection.send(b"$-1\r\n")
            return

        zset = entry.value
        distance = zset.geodist(member1, member2, unit)

        if distance is None:
            connection.send(b"$-1\r\n")
        else:
            dist_str = f"{distance:.4f}"
            dist_bytes = dist_str.encode('utf-8')
            response = f"${len(dist_bytes)}\r\n".encode('utf-8')
            response += dist_bytes + b"\r\n"
            connection.send(response)