from app.functions.registry import register_command
import app.server_config as server_config
import binascii

@register_command('psync')
def handle_psync(connection, args):
    with open('emp_hex.txt', 'rb') as f:
        EMPTY_RDB_HEX = f.read()

    repl_id = server_config.get_config("master_replid")
    offset = server_config.get_config("master_repl_offset")

    response_str = f"+FULLRESYNC {repl_id} {offset}\r\n"
    connection.send(response_str.encode('utf-8'))

    rdb_bytes = binascii.unhexlify(EMPTY_RDB_HEX)

    rdb_response = f"${len(rdb_bytes)}\r\n".encode('utf-8')
    rdb_response += rdb_bytes

    connection.send(rdb_response)