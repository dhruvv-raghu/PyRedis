import time
import app.storage as storage
# Make sure your import is relative for your structure
from ..registry import register_command

@register_command('blpop')
def handle_blpop(connection, args):
    if len(args) < 2:
        connection.send(b"-ERR wrong number of arguments for 'blpop' command\r\n")
        return

    keys = args[:-1]
    timeout_str = args[-1]

    try:
        timeout = float(timeout_str)
        if timeout < 0:
            raise ValueError
    except ValueError:
        connection.send(b"-ERR timeout is not a valid float or out of range\r\n")
        return

    start_time = time.time()

    # The outer loop is to re-check after being woken up
    while True:
        # FIX: The *entire* check-and-wait logic must be inside the 'with' block
        with storage.DATA_CONDITION:
            # --- 1. Try to find a value (non-blocking) ---
            for key in keys:
                entry = storage.get_entry_and_check_type(connection, key, list)

                if entry is None and key in storage.DATA_STORE:
                    # This was a WRONGTYPE error
                    return

                if entry and entry.value:
                    # Found a value! Pop it.
                    value = entry.value.pop(0)

                    key_bytes = key.encode('utf-8')
                    value_bytes = value.encode('utf-8')

                    response = b"*2\r\n"
                    response += f"${len(key_bytes)}\r\n".encode('utf-8')
                    response += key_bytes + b"\r\n"
                    response += f"${len(value_bytes)}\r\n".encode('utf-8')
                    response += value_bytes + b"\r\n"

                    connection.send(response)
                    return # We are done

            # --- 2. No value found, check for timeout ---
            elapsed = time.time() - start_time
            if timeout > 0 and elapsed >= timeout:
                connection.send(b"$-1\r\n") # (nil) for timeout
                return

            # --- 3. No timeout, so wait (now safely inside the lock) ---
            try:
                if timeout == 0:
                    storage.DATA_CONDITION.wait() # Wait forever
                else:
                    remaining = timeout - elapsed
                    # Ensure remaining is not negative
                    storage.DATA_CONDITION.wait(timeout=max(0, remaining))
            except Exception:
                # Connection was likely closed
                return