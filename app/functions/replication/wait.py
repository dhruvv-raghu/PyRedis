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

    # Handle WAIT 0 case correctly
    if num_replicas_required <= 0:
        connection.send(f":{num_connected}\r\n".encode('utf-8'))
        return

    master_offset_target = server_config.get_config("master_bytes_propagated")
    if not isinstance(master_offset_target, int):
        master_offset_target = 0

    # --- SIMPLIFIED LOGIC ---

    # Calculate initial acks to potentially skip GETACK/waiting
    initial_acks = 0
    replicas_info = replication_store.get_connected_replicas_info()
    for _, offset in replicas_info:
        current_offset = -1
        if isinstance(offset, int): current_offset = offset
        if current_offset >= master_offset_target: initial_acks += 1

    # Optimization: If goal met before any writes/waiting, return required count (as per Redis behavior)
    if initial_acks >= num_replicas_required:
        connection.send(f":{num_connected}\r\n".encode('utf-8'))  # Redis actually returns num_connected here
        return

    # If not met, request updates and start timer
    replication_store.propagate_to_replicas(["REPLCONF", "GETACK", "*"])
    start_time = time.time()
    final_acknowledged_count = initial_acks  # Track the count

    while True:
        # Calculate current state
        current_acks = 0
        replicas_info = replication_store.get_connected_replicas_info()

        if not replicas_info:  # Optimization: no replicas left
            final_acknowledged_count = 0
            break

        for _, offset in replicas_info:
            replica_offset = -1
            if isinstance(offset, int): replica_offset = offset
            if replica_offset >= master_offset_target:
                current_acks += 1

        final_acknowledged_count = current_acks  # Update count

        # Check if condition met
        if final_acknowledged_count >= num_replicas_required:
            break

        # Check for timeout *after* checking condition
        elapsed_ms = (time.time() - start_time) * 1000
        if timeout_ms > 0 and elapsed_ms >= timeout_ms:
            break  # Timeout, use the 'final_acknowledged_count' from this iteration

        time.sleep(0.01)  # Small sleep

    # Return the number of replicas that acknowledged within the time
    connection.send(f":{final_acknowledged_count}\r\n".encode('utf-8'))