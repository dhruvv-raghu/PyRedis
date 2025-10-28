# app/replication_store.py

import threading
import app.server_config as server_config


REPLICA_STATE={}
REPLICA_LOCK = threading.RLock()


def add_replica(connection):
    with REPLICA_LOCK:
        REPLICA_STATE[connection] = 0

def update_replica_offset(connection, offset):
    with REPLICA_LOCK:
        if connection in REPLICA_STATE:
            REPLICA_STATE[connection] += max(REPLICA_STATE[connection], offset)


def get_connected_replicas_info():
    with REPLICA_LOCK:
        return list(REPLICA_STATE.items())

def get_num_connected_replicas():
    with REPLICA_LOCK:
        return len(REPLICA_STATE)

def remove_replica(connection):
    with REPLICA_LOCK:
        if connection in REPLICA_STATE:
            del REPLICA_STATE[connection]
            print("DEBUG: Replica removed from store")


def propagate_to_replicas(parts):
    if not REPLICA_STATE:
        return

    # --- Build command using bytes directly ---
    # 1. Start with the array header
    command_bytes = f"*{len(parts)}\r\n".encode('utf-8')

    # 2. Append each part as a Bulk String
    for part in parts:
        part_bytes = part.encode('utf-8')
        # Append $<length>\r\n
        command_bytes += f"${len(part_bytes)}\r\n".encode('utf-8')
        # Append <data>\r\n
        command_bytes += part_bytes + b'\r\n'
    # --- End of command building ---

    # 3. Update master offset with the *correct* total length
    server_config.add_propagated_bytes(len(command_bytes))

    dead_replicas = []
    replica_connections = []
    with REPLICA_LOCK:
        replica_connections = list(REPLICA_STATE.keys())

    for conn in replica_connections:
        try:
            # 4. Send the complete command bytes
            conn.sendall(command_bytes)
        except (IOError, ConnectionError) as e:
            print(f"Failed to propagate to replica: {e}. Marking for removal.")
            dead_replicas.append(conn)

    # Clean up any dead connections
    if dead_replicas:
        for conn in dead_replicas:
            remove_replica(conn)