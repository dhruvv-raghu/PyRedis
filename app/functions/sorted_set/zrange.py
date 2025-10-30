import app.storage as storage
from ..registry import register_command
from app.sorted_set import RedisSortedSet


@register_command('zrange')
def handle_zrange(connection, args):
    if len(args) < 3 or len(args) > 4:
        connection.send(b"-ERR wrong number of arguments for 'zrange' command\r\n")
        return

    key = args[0]
    with_scores = False

    try:
        start = int(args[1])
        stop = int(args[2])
    except ValueError:
        connection.send(b"-ERR value is not an integer or out of range\r\n")
        return

    if len(args) == 4:
        if args[3].lower() == 'withscores':
            with_scores = True
        else:
            connection.send(b"-ERR syntax error\r\n")
            return

    response_items = []
    with storage.DATA_LOCK:
        entry = storage.get_entry_and_check_type(connection, key, RedisSortedSet)

        if entry is None:
            if key not in storage.DATA_STORE:
                connection.send(b"*0\r\n")
            return

        zset = entry.value
        results = zset.zrange(start, stop)

        if with_scores:
            for member, score in results:
                response_items.append(member)
                response_items.append(str(score))
        else:
            for member, score in results:
                response_items.append(member)

    response = f"*{len(response_items)}\r\n".encode('utf-8')
    for item in response_items:
        item_bytes = item.encode('utf-8')
        response += f"${len(item_bytes)}\r\n".encode('utf-8')
        response += item_bytes + b"\r\n"

    connection.send(response)