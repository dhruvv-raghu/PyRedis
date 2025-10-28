import app.storage as storage
import app.server_config as server_config
from ..registry import register_command
import binascii  # Keep this import

# --- THIS IS THE FIX ---
# Hardcode the hex string instead of reading from a file.
# This avoids any FileNotFoundError.
EMPTY_RDB_HEX = "524544495330303131fa0972656469732d76657205372e322e30fa0a72656469732d62697473c040fa056374696d65c26d08bc65fa08757365642d6d656d02b0c0fffa0c7265706c2d6f66667365740100ff7f68233f21f424"

@register_command('psync')
def handle_psync(connection, args):
    repl_id = server_config.get_config("master_replid")
    offset = server_config.get_config("master_repl_offset")

    response_str = f"+FULLRESYNC {repl_id} {offset}\r\n"
    connection.send(response_str.encode('utf-8'))

    # This code is now safe
    rdb_bytes = binascii.unhexlify(EMPTY_RDB_HEX)

    rdb_response = f"${len(rdb_bytes)}\r\n".encode('utf-8')
    rdb_response += rdb_bytes

    connection.send(rdb_response)