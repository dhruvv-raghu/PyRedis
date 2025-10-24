# functions/get.py

import time
from app.functions.registry import register_command
import app.storage as storage


@register_command('get')
def handle_get(connection, args):
    if len(args) != 1:
        connection.send(b"-ERR wrong number of arguments for 'get' command\r\n")
        return

    key = args[0]

    # Acquire the lock to safely read (and possibly delete)
    with storage.DATA_LOCK:
        item = storage.DATA_STORE.get(key)

        if item is None:
            # RESP Null
            connection.send(b"$-1\r\n")
            return

        value, expiry_timestamp = item

        # --- Expiry Check ---
        # This is "passive expiration"
        if expiry_timestamp and time.time() > expiry_timestamp:
            # Key has expired! Delete it and return Null.
            del storage.DATA_STORE[key]
            connection.send(b"$-1\r\n")
            return

        # --- Key is valid ---
        # Send the value as a RESP Bulk String
        response = f"${len(value)}\r\n{value}\r\n"
        connection.send(response.encode('utf-8'))