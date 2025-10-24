#functions/set.py

from app.functions.registry import register_command
import time
import app.storage #noqa

@register_command('set')
def handle_set(connection, args):
    if not args:
        connection.send(b'Arguments are not provided\r\n')

    if len(args) <= 2:
        connection.send(b"-ERR wrong number of arguments for 'set' command\r\n")
        return

    key = args[0]
    value = args[1]
    expiry_seconds= None

    if len(args) > 2:
        if args[2].lower() == 'ex' and len(args) == 4:
            try:
                expiry_seconds = int(args[3])
                if expiry_seconds is None or expiry_seconds < 0:
                    connection.send(b"-ERR invalid expire time in 'set' command\r\n")
                    return
            except ValueError:
                connection.send(b"-ERR value is not an integer or out of range\r\n")
        else:
            connection.send(b"-ERR syntax error\r\n")
            return

    expiry_timestamp = None
    if expiry_seconds:
        expiry_timestamp = time.time() + expiry_seconds

    with storage.DATA_LOCK:
        storage.DATA_STORE[key] = (value, expiry_timestamp)

