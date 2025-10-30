import app.storage as storage
from ..registry import register_command
from app.sorted_set import RedisSortedSet


@register_command('zcard')
def handle_zcard(connection, args):
    if len(args) != 1:
        connection.send(b"-ERR wrong number of arguments for 'zcard' command\r\n")
        return

    key = args[0]

    with storage.DATA_LOCK:
        entry = storage.get_entry_and_check_type(connection, key, RedisSortedSet)

        if entry is None:
            if key not in storage.DATA_STORE:
                connection.send(b":0\r\n")
            return

        zset = entry.value
        count = zset.zcard()
        connection.send(f":{count}\r\n".encode('utf-8'))