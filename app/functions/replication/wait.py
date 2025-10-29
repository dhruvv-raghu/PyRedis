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

    # Handle WAIT 0 - returns immediately with current connected count
    if num_replicas_required <= 0:
         connection.send(f":{num_connected}\r\n".encode('utf-8'))
         return

    master_offset_target = server_config.get_config("master_bytes_propagated")
    if not isinstance(master_offset_target, int):
        # Should not happen if initialized correctly, but default defensively
        master_offset_target = 0

    # --- Full WAIT Logic ---

    # 1. Check initial state: How many replicas *already* meet the offset?
    initial_acks = 0
    replicas_info = replication_store.get_connected_replicas_info()
    for _, offset in replicas_info:
        current_offset = -1 # Default if offset is None or invalid
        if isinstance(offset, int):
            current_offset = offset
        if current_offset >= master_offset_target:
            initial_acks += 1

    # 2. Optimization: If already satisfied, return immediately.
    #    Redis returns the number *required* if met *before* waiting/timeout.
    #    However, some interpretations/tests might expect num_connected.
    #    Let's return the actual count that met the criteria initially.
    if initial_acks >= num_replicas_required:
         # Return the number that initially met the requirement
         connection.send(f":{initial_acks}\r\n".encode('utf-8'))
         # Alternatively, Redis spec sometimes implies returning num_connected here.
         # If the above fails tests:
         # connection.send(f":{num_connected}\r\n".encode('utf-8'))
         return

    # 3. If not initially satisfied and timeout > 0, request updates
    if timeout_ms > 0: # Only send GETACK if we might actually wait
        replication_store.propagate_to_replicas(["REPLCONF", "GETACK", "*"])

    start_time = time.time()
    # Track the count of replicas that meet the target within the loop
    acknowledged_count = initial_acks

    # 4. Enter wait loop
    while True:
        # Calculate current ACKs based on latest info from replication_store
        current_acks = 0
        replicas_info = replication_store.get_connected_replicas_info()
        num_currently_connected = len(replicas_info) # Get current count

        # Optimization: If no replicas are connected, we can stop waiting
        if not replicas_info:
            acknowledged_count = 0
            break

        for _, offset in replicas_info:
            replica_offset = -1 # Default
            if isinstance(offset, int):
                replica_offset = offset
            if replica_offset >= master_offset_target:
                current_acks += 1

        acknowledged_count = current_acks # Update the count for this iteration

        # 5. Check if condition is met
        if acknowledged_count >= num_replicas_required:
            break # Goal met

        # 6. Check for timeout *after* checking condition
        elapsed_ms = (time.time() - start_time) * 1000
        # Check timeout only if timeout_ms is not infinite (0)
        if timeout_ms > 0 and elapsed_ms >= timeout_ms:
            # Timeout occurred, break and use the 'acknowledged_count' from this iteration
            break

        # 7. Short sleep only if goal not met and not timed out
        time.sleep(0.01) # 10ms sleep to avoid busy-waiting

    # 8. Return the final count calculated *before* the loop exited
    connection.send(f":{acknowledged_count}\r\n".encode('utf-8'))