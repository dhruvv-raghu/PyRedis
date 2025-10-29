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

    # --- SIMPLIFIED LOOP LOGIC ---

    # Check initial state first
    acknowledged_count = 0
    replicas_info = replication_store.get_connected_replicas_info()
    for _, offset in replicas_info:
        current_offset = -1
        if isinstance(offset, int): current_offset = offset
        if current_offset >= master_offset_target: acknowledged_count += 1

    # Optimization: If goal met or no replicas connected, return early
    if acknowledged_count >= num_replicas_required or not replicas_info:
         connection.send(f":{acknowledged_count}\r\n".encode('utf-8'))
         return

    # If not met, request updates and start timer
    replication_store.propagate_to_replicas(["REPLCONF", "GETACK", "*"])
    start_time = time.time()

    while True:
        # Calculate current ACKs
        current_acks = 0
        replicas_info = replication_store.get_connected_replicas_info()
        num_currently_connected = len(replicas_info) # Get current count

        for _, offset in replicas_info:
            replica_offset = -1
            if isinstance(offset, int): replica_offset = offset
            if replica_offset >= master_offset_target:
                current_acks += 1

        acknowledged_count = current_acks # Update count

        # Check if condition met
        if acknowledged_count >= num_replicas_required:
            break # Goal met

        # Check for timeout *after* checking condition
        elapsed_ms = (time.time() - start_time) * 1000
        if timeout_ms > 0 and elapsed_ms >= timeout_ms:
            # Timeout occurred, break and use the latest 'acknowledged_count'
            break

        # Sleep only if we haven't met goal and haven't timed out
        time.sleep(0.01)

    # Return the final count calculated *before* the loop exited
    connection.send(f":{acknowledged_count}\r\n".encode('utf-8'))