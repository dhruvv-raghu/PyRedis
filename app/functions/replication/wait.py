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

    num_connected = replication_store.get_num_connected_replicas()

    if num_replicas_required <= 0:
         connection.send(f":{num_connected}\r\n".encode('utf-8'))
         return

    master_offset_target = server_config.get_config("master_bytes_propagated")
    if not isinstance(master_offset_target, int):
        master_offset_target = 0

    initial_acks = 0
    replicas_info_initial = replication_store.get_connected_replicas_info()
    for _, offset in replicas_info_initial:
         current_replica_offset = -1
         if isinstance(offset, int):
             current_replica_offset = offset
         if current_replica_offset >= master_offset_target:
             initial_acks += 1

    if initial_acks >= num_replicas_required:
         connection.send(f":{num_connected}\r\n".encode('utf-8'))
         return

    replication_store.propagate_to_replicas(["REPLCONF", "GETACK", "*"])

    start_time = time.time()
    # --- FIX: Initialize count *before* the loop ---
    current_acknowledged_count = initial_acks

    while True:
        # Re-check current state
        current_acknowledged_count = 0 # Recalculate each time
        replicas_info = replication_store.get_connected_replicas_info()
        num_currently_connected = len(replicas_info) # Get current count

        # If no replicas are connected anymore, result must be 0
        if not replicas_info and num_replicas_required > 0:
             current_acknowledged_count = 0
             break

        for conn, offset in replicas_info:
            replica_offset = -1
            if isinstance(offset, int):
                replica_offset = offset

            if replica_offset >= master_offset_target:
                current_acknowledged_count += 1

        # Check if enough replicas have acknowledged
        if current_acknowledged_count >= num_replicas_required:
            break # Condition met

        # Check for timeout
        elapsed_ms = (time.time() - start_time) * 1000
        if timeout_ms > 0 and elapsed_ms >= timeout_ms:
            # --- FIX: Don't recalculate on timeout, use the latest count ---
            # The 'current_acknowledged_count' from this loop iteration
            # already reflects the state at the time of timeout.
            break # Timed out

        # Short sleep
        time.sleep(0.01)

    # --- FIX: Return the last calculated count ---
    connection.send(f":{current_acknowledged_count}\r\n".encode('utf-8'))