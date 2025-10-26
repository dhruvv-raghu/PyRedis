from app.functions.registry import register_command
import app.storage as storage

@register_command('type')
def handle_type(connection, args):
    if len(args) != 1:
        connection.send(b"-ERR wrong number of arguments for 'type' command\r\n")
        return

    key = args[0]
    with storage.DATA_LOCK:
        entry = storage.get_entry(key)
        if entry is None:
            connection.send(b'+none\r\n')
            return

        if isinstance(entry.value, str):
            connection.send(b'+string\r\n')
        elif isinstance(entry.value, list):
            connection.send(b'+list\r\n')
        else:
            connection.send(b'+unknown\r\n')