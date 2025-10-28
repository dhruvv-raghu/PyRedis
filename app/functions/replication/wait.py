# app/functions/replication/wait.py

import time
import app.storage as storage
import app.server_config as server_config
import app.replication_store as replication_store
from ..registry import register_command

@register_command('wait')
def handle_wait(connection, args):
    if server_config.get_config("role") != "master":
        connection.send(b"-ERR WAIT cannot be used with replica.")
        return

    if len(args) != 2:
        connection.send(b"-ERR wrong number of arguments for 'wait' command\r\n")
        return

    try:
        num_replicas_required = int(args[0])
        timeout_ms = int(args[1])
    except ValueError:
        connection.send(b"-ERR value is not an integer or out of range\r\n")
        return

    if num_replicas_required == 0:
         num_connected = replication_store.get_num_connected_replicas()
         connection.send(f":{num_connected}\r\n".encode('utf-8'))
         return

    master_offset_target = server_config.get_config("master_bytes_propagated")
    if master_offset_target is None: master_offset_target = 0

    start_time = time.time()
    acknowledged_count = 0

    while True:
        acknowledged_count = 0
        replicas_info = replication_store.get_connected_replicas_info()

        if not replicas_info and num_replicas_required > 0:
             break

        for conn, offset in replicas_info:
            if offset >= master_offset_target and offset is not None:
                acknowledged_count += 1

        if acknowledged_count >= num_replicas_required:
            break

        elapsed_ms = (time.time() - start_time) * 1000
        if 0 < timeout_ms <= elapsed_ms:
            break

        time.sleep(0.01)

    connection.send(f":{acknowledged_count}\r\n".encode('utf-8'))