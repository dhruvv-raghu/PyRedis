#stream/xread.py

import app.storage as storage
from app.functions.registry import register_command
from app.stream_data import StreamID
from app.functions.stream.stream_helpers import parse_xread_args, find_stream_entries, format_xread_response
import time


@register_command('xread')
def handle_xread(connection, args):
    streams_to_read, count, block_ms, err = parse_xread_args(args)
    if err:
        connection.send(err.encode('utf-8') + b"\r\n")
        return

    for id_str in streams_to_read.values():
        if id_str != '$' and StreamID.from_string(id_str) is None:
            connection.send(b"-ERR Invalid stream ID specified\r\n")
            return

    start_time = time.time()

    while True:
        with storage.DATA_CONDITION:
            results = find_stream_entries(streams_to_read, count, connection)

            if results:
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
            if 0 < block_ms <= elapsed_ms:
                # Timeout expired, send (nil)
                connection.send(b"$-1\r\n")
                return

            # --- 4. Wait for data ---
            try:
                if block_ms == 0:
                    storage.DATA_CONDITION.wait()  # Wait forever
                else:
                    remaining_ms = block_ms - elapsed_ms
                    storage.DATA_CONDITION.wait(timeout=remaining_ms / 1000.0)
            except Exception:
                # Client disconnected
                return

