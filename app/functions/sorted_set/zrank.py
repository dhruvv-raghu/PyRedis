import app.storage as storage
from ..registry import register_command
from app.sorted_set import RedisSortedSet


@register_command('zrank')
def handle_zrank(connection, args):
    if len(args) != 2:
        connection.send(b"-ERR wrong number of arguments for 'zrank' command\r\n")
        return

    key = args[0]
    member = args[1]

    with storage.DATA_LOCK:
        entry = storage.get_entry_and_check_type(connection, key, RedisSortedSet)

        if entry is None:
            if key not in storage.DATA_STORE:
                connection.send(b"$-1\r\n")
            return

        zset = entry.value
        rank = zset.zrank(member)

        if rank is None:
            connection.send(b"$-1\r\n")
        else:
            connection.send(f":{rank}\r\n".encode('utf-8'))