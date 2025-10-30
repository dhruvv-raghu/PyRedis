import app.storage as storage
from app.functions.registry import register_command
from app.sorted_set import RedisSortedSet
from app.geo_utils import EARTH_RADIUS, convert_distance


def parse_geo_center(args, zset):
    if args[0].lower() == 'frommember':
        member = args[1]
        pos = zset.geopos(member)
        if pos is None:
            raise ValueError(f"member {member} does not exist")
        return pos, args[2:]
    elif args[0].lower() == 'fromlonlat':
        lon = float(args[1])
        lat = float(args[2])
        return (lon, lat), args[3:]
    else:
        raise ValueError("syntax error")


def parse_geo_shape(args):
    if args[0].lower() == 'byradius':
        radius = float(args[1])
        unit = args[2].lower()
        if unit not in EARTH_RADIUS:
            raise ValueError(f"unsupported unit {unit}")
        return ("radius", radius, unit), args[3:]
    elif args[0].lower() == 'bybox':
        raise ValueError("BYBOX not supported")
    else:
        raise ValueError("syntax error")


@register_command('geosearch')
def handle_geosearch(connection, args):
    if len(args) < 5:
        connection.send(b"-ERR wrong number of arguments for 'geosearch' command\r\n")
        return

    key = args[0]
    remaining_args = args[1:]

    with storage.DATA_LOCK:
        entry = storage.get_entry_and_check_type(connection, key, RedisSortedSet)

        if entry is None:
            if key not in storage.DATA_STORE:
                connection.send(b"*0\r\n")
            return

        zset = entry.value

        try:
            (center_lon, center_lat), remaining_args = parse_geo_center(remaining_args, zset)
            (shape, radius, unit), remaining_args = parse_geo_shape(remaining_args)
            search_results = zset.geosearch(center_lon, center_lat, radius, unit)
            response_items = [member for member, dist in search_results]

        except ValueError as e:
            connection.send(f"-ERR {e}\r\n".encode('utf-8'))
            return
        except Exception:
            connection.send(b"-ERR syntax error\r\n")
            return

    response = f"*{len(response_items)}\r\n".encode('utf-8')
    for item in response_items:
        item_bytes = item.encode('utf-8')
        response += f"${len(item_bytes)}\r\n".encode('utf-8')
        response += item_bytes + b"\r\n"

    connection.send(response)