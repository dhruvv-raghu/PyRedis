import app.storage as storage
from ..registry import register_command
from app.sorted_set import RedisSortedSet  # Use the ZSET class


@register_command('geopos')
def handle_geopos(connection, args):
    if len(args) < 2:
        connection.send(b"-ERR wrong number of arguments for 'geopos' command\r\n")
        return

    key = args[0]
    members = args[1:]
    results = []

    with storage.DATA_LOCK:
        entry = storage.get_entry_and_check_type(connection, key, RedisSortedSet)

        if entry is None:
            if key not in storage.DATA_STORE:
                for _ in members:
                    results.append(None)
            else:
                return
        else:
            zset = entry.value
            for member in members:
                pos = zset.geopos(member)
                results.append(pos)

    response = f"*{len(results)}\r\n".encode('utf-8')
    for pos in results:
        if pos is None:
            response += b"*-1\r\n"  # (nil)
        else:
            # pos is (long, lat)
            longitude_str = str(pos[0])
            latitude_str = str(pos[1])

            response += b"*2\r\n"
            response += f"${len(longitude_str)}\r\n{longitude_str}\r\n".encode('utf-8')
            response += f"${len(latitude_str)}\r\n{latitude_str}\r\n".encode('utf-8')

    connection.send(response)