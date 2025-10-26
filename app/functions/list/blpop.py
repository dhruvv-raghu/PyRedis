import time

import app.storage as storage
from app.functions.registry import register_command
import time

@register_command('blpop')
def handle_blpop(connection, args):
    if len(args) < 2:
        connection.send(b"-ERR wrong number of arguments for 'blpop' command\r\n")
        return

    keys= args[: -1]
    timeout = args[-1]
    try:
        timeout = float(timeout)
        if timeout < 0.0:
            raise ValueError
    except ValueError:
        connection.send(b"-ERR timeout is not a valid float or out of range\r\n")
        return

    start = time.time()

    while True:
        while storage.DATA_CONDITION:
            for key in keys:
                entry = storage.get_entry_and_check_type(connection, key, list)

                if entry is None and key in storage.DATA_STORE:
                    return

                if entry and entry.value:
                    value= entry.value.pop(0)
                    key_bytes= key.encode('utf-8')
                    value_bytes= value.encode('utf-8')

                    response = b'*2\r\n'
                    response += f'${len(key_bytes)}\r\n'.encode('utf-8')
                    response += key_bytes+b'\r\n'
                    response += f'${len(value_bytes)}\r\n'.encode('utf-8')
                    response += value_bytes + b'\r\n'

                    connection.send(response)
                    return

            elapsed = time.time() - start
            if timeout > 0 and elapsed >= timeout:
                connection.send(b'$-1\r\n')
                return

            try:
                if timeout == 0:
                    storage.DATA_CONDITION.wait()
                else:
                    remaining = timeout - elapsed
                    storage.DATA_CONDITION.wait(remaining)
            except Exception:
                return
