import app.storage as storage
from ..registry import register_command
from app.sorted_set import RedisSortedSet


@register_command('zrem')
def handle_zrem(connection, args):
    if len(args) < 2:
        connection.send(b"-ERR wrong number of arguments for 'zrem' command\r\n")
        return

    key = args[0]
    members = args[1:]

    with storage.DATA_LOCK:
        entry = storage.get_entry_and_check_type(connection, key, RedisSortedSet)

        if entry is None:
            if key not in storage.DATA_STORE:
                connection.send(b":0\r\n")
            return

        zset = entry.value
        removed_count = zset.zrem(members)
        connection.send(f":{removed_count}\r\n".encode('utf-8'))