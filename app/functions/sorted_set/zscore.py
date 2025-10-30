import app.storage as storage
from ..registry import register_command
from app.sorted_set import RedisSortedSet


@register_command('zscore')
def handle_zscore(connection, args):
    if len(args) != 2:
        connection.send(b"-ERR wrong number of arguments for 'zscore' command\r\n")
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
        score = zset.zscore(member)

        if score is None:
            connection.send(b"$-1\r\n")
        else:
            score_str = str(score)
            score_bytes = score_str.encode('utf-8')
            response = f"${len(score_bytes)}\r\n".encode('utf-8')
            response += score_bytes + b"\r\n"
            connection.send(response)