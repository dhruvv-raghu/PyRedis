import app.storage as storage
from ..registry import register_command
from app.stream_data import RedisStream
from app.sorted_set import RedisSortedSet

@register_command('type')
def handle_type(connection, args):
    if len(args) != 1:
        connection.send(b"-ERR wrong number of arguments for 'type' command\r\n")
        return

    key = args[0]

    with storage.DATA_LOCK:
        entry = storage.get_entry(key)

        if entry is None:
            type_name = b"+none\r\n"
        else:
            # Match on the value itself
            match entry.value:
                case str():
                    type_name = b"+string\r\n"
                case list():
                    type_name = b"+list\r\n"
                case RedisStream():
                    type_name = b"+stream\r\n"
                case RedisSortedSet():
                    type_name = b"+zset\r\n"
                case _:
                    # Fallback for any other types
                    type_name = b"+unknown\r\n"

        connection.send(type_name)