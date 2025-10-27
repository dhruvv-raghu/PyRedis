import app.storage as storage
from ..registry import register_command  # Use relative .. import
from app.stream_data import RedisStream, StreamID
import sys
import time

# --- Helper Function 1: Argument Parser ---

def parse_xread_args(args):
    if 'streams' not in [arg.lower() for arg in args]:
        return None, None, None, "-ERR 'STREAMS' keyword not found"

    count = sys.maxsize
    block_ms = None

    stream_index = -1
    for i, arg in enumerate(args):
        if arg.lower() == 'count':
            if i + 1 >= len(args):
                return None, None, None, "-ERR syntax error"
            try:
                count = int(args[i + 1])
                if count < 1:
                    return None, None, None, "-ERR syntax error"
            except ValueError:
                return None, None, None, "-ERR value is not an integer or out of range"

        if arg.lower() == 'block':
            if i + 1 >= len(args):
                return None, None, None, "-ERR syntax error"
            try:
                block_ms = int(args[i + 1])
                if block_ms < 0:
                    raise ValueError
            except ValueError:
                return None, None, None, "-ERR timmeout is not a valid integer or out of range"

        if arg.lower() == 'streams':
            stream_index = i
            break

    if stream_index == -1:
        return None, None, None, "-ERR 'STREAMS' keyword not found or 'BLOCK' without timeout"

    stream_args = args[stream_index + 1:]

    if not stream_args:
        return None, None, None, "-ERR syntax error"

    num_keys = len(stream_args) // 2
    if len(stream_args) % 2 != 0:
        return None, None, None, "-ERR Unbalanced 'STREAMS' key-id list"

    keys = stream_args[:num_keys]
    id_strs = stream_args[num_keys:]

    return dict(zip(keys, id_strs)), count, block_ms, None

# --- Helper Function 2: Data Finder ---

def find_stream_entries(streams_to_read, count, connection):
    """
    Helper function to find entries *without* locking.
    Assumes the DATA_LOCK is already held.
    """
    results = []
    for key, id_str in streams_to_read.items():
        entry = storage.get_entry_and_check_type(connection, key, RedisStream)

        if entry is None:
            continue
        stream = entry.value

        start_id = None
        if id_str == '$':
            start_id = stream.last_id
        else:
            start_id = StreamID.from_string(id_str)
            if start_id is None:
                continue # Will be caught by main handler

        stream_results = []
        for entry_id, fields_dict in stream.entries:
            if entry_id > start_id:
                stream_results.append((entry_id, fields_dict))
                if len(stream_results) >= count:
                    break

        if stream_results:
            results.append((key, stream_results))
    return results

# --- Helper Function 3: Response Formatter ---

def format_xread_response(results):
    """
    Helper function to format the RESP response.
    """
    response = f"*{len(results)}\r\n".encode('utf-8')
    for key, entries in results:
        response += b"*2\r\n"
        response += f"${len(key)}\r\n{key}\r\n".encode('utf-8')
        response += f"*{len(entries)}\r\n".encode('utf-8')

        for entry_id, fields_dict in entries:
            response += b"*2\r\n"
            id_str = str(entry_id)
            response += f"${len(id_str)}\r\n{id_str}\r\n".encode('utf-8')

            num_fields = len(fields_dict) * 2
            response += f"*{num_fields}\r\n".encode('utf-8')
            for k, v in fields_dict.items():
                response += f"${len(k)}\r\n{k}\r\n".encode('utf-8')
                response += f"${len(v)}\r\n{v}\r\n".encode('utf-8')
    return response

# --- Main Command Handler ---

@register_command('xread')
def handle_xread(connection, args):
    streams_to_read, count, block_ms, err = parse_xread_args(args)
    if err:
        connection.send(err.encode('utf-8') + b"\r\n")
        return

    # Check for invalid IDs *before* blocking
    for id_str in streams_to_read.values():
        if id_str != '$' and StreamID.from_string(id_str) is None:
            connection.send(b"-ERR Invalid stream ID specified\r\n")
            return

    start_time = time.time()

    while True:
        with storage.DATA_CONDITION:
            # --- 1. Try to find entries ---
            results = find_stream_entries(streams_to_read, count, connection)

            if results:
                # Found data, send it and we're done
                response = format_xread_response(results)
                connection.send(response)
                return

            # --- 2. No data found. Are we blocking? ---
            if block_ms is None:
                # No 'BLOCK' arg, just send (nil)
                connection.send(b"$-1\r\n")
                return

            # --- 3. We are blocking. Check for timeout ---
            elapsed_ms = (time.time() - start_time) * 1000
            if block_ms > 0 and elapsed_ms >= block_ms:
                # Timeout expired, send (nil)
                connection.send(b"$-1\r\n")
                return

            # --- 4. Wait for data ---
            try:
                if block_ms == 0:
                    storage.DATA_CONDITION.wait()  # Wait forever
                else:
                    remaining_ms = block_ms - elapsed_ms
                    storage.DATA_CONDITION.wait(timeout=max(0, remaining_ms / 1000.0))
            except Exception:
                # Client disconnected
                return