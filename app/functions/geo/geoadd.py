import app.storage as storage
from ..registry import register_command
from app.sorted_set import RedisSortedSet


@register_command('geoadd')
def handle_geoadd(connection, args):
    if len(args) < 4 or (len(args) - 1) % 3 != 0:
        connection.send(b"-ERR wrong number of arguments for 'geoadd' command\r\n")
        return

    key = args[0]
    geo_triplets = args[1:]
    added_count = 0

    with storage.DATA_LOCK:
        entry = storage.get_entry_and_check_type(connection, key, RedisSortedSet)

        if entry is None:
            if key not in storage.DATA_STORE:
                zset = RedisSortedSet()
                entry = storage.DataEntry(zset)
                storage.DATA_STORE[key] = entry
            else:
                return

        zset = entry.value

        try:
            for i in range(0, len(geo_triplets), 3):
                longitude = geo_triplets[i]
                latitude = geo_triplets[i + 1]
                member = geo_triplets[i + 2]
                added_count += zset.geoadd(longitude, latitude, member)
        except ValueError as e:
            err_str = str(e)
            if "not a float" in err_str:
                connection.send(b"-ERR value is not a valid float\r\n")
            elif "invalid longitude" in err_str or "invalid latitude" in err_str:
                connection.send(b"-ERR invalid longitude,latitude pair\r\n")
            else:
                connection.send(f"-ERR {err_str}\r\n".encode('utf-8'))
            return
        except IndexError:
            connection.send(b"-ERR syntax error\r\n")
            return

    connection.send(f":{added_count}\r\n".encode('utf-8'))