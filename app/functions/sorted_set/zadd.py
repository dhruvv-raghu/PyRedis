import app.storage as storage
from ..registry import register_command
from app.sorted_set import RedisSortedSet  # Import our new class


@register_command('zadd')
def handle_zadd(connection, args):
    if len(args) < 3 or (len(args) - 1) % 2 != 0:
        connection.send(b"-ERR wrong number of arguments for 'zadd' command\r\n")
        return

    key = args[0]
    score_member_pairs = args[1:]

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
        else:
            zset = entry.value

        try:
            for i in range(0, len(score_member_pairs), 2):
                score = score_member_pairs[i]
                member = score_member_pairs[i + 1]
                added_count += zset.zadd(score, member)
        except ValueError as e:
            connection.send(b"-ERR value is not a valid float\r\n")
            return

    connection.send(f":{added_count}\r\n".encode('utf-8'))