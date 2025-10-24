# app/functions/set.py

import time
# Make sure your imports match your structure
from app.functions.registry import register_command
import app.storage as storage

@register_command('set')
def handle_set(connection, args):
    # This check allows 2 or more arguments.
    if len(args) < 2:
        connection.send(b"-ERR wrong number of arguments for 'set' command\r\n")
        return

    key = args[0]
    value = args[1]
    expiry_timestamp = None

    # --- Parse options (like EX) ---
    # This block is only entered if there are *more* than 2 args
    if len(args) > 2:
        if args[2].lower() == 'ex' and len(args) == 4:
            try:
                expiry_seconds = int(args[3])
                if expiry_seconds <= 0:
                    connection.send(b"-ERR invalid expire time in 'set' command\r\n")
                    return
                # time.time() is in seconds. We store the absolute time of expiry.
                expiry_timestamp = time.time() + expiry_seconds
            except ValueError:
                connection.send(b"-ERR value is not an integer or out of range\r\n")
                return
        elif args[2].lower() == 'px' and len(args) == 4:
            try:
                expiry_seconds = int(args[3])/1000
                if expiry_seconds <= 0:
                    connection.send(b"-ERR invalid expire time in 'set' command\r\n")
                expiry_timestamp = time.time() + expiry_seconds
            except ValueError:
                connection.send(b"-ERR value is not an integer or out of range\r\n")
                return
        else:
            # Catches "SET a b c" or "SET a b EX"
            connection.send(b"-ERR syntax error\r\n")
            return

    # --- Store the data ---
    # This code runs if len(args) == 2 OR if len(args) == 4 with valid 'EX'
    with storage.DATA_LOCK:
        storage.DATA_STORE[key] = (value, expiry_timestamp)

    # Send a simple string reply
    connection.send(b"+OK\r\n")