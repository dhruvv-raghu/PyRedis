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
    if not REPLICA_STATE: # Check the new dict
        return

    resp_command = f"*{len(parts)}\r\n"
    command_bytes = resp_command.encode('utf-8')
    server_config.add_propagated_bytes(len(command_bytes))

    dead_replicas = []

    replica_connections = []
    with REPLICA_LOCK:
        replica_connections = list(REPLICA_STATE.keys()) # Get connections

    for conn in replica_connections: # Iterate outside lock to send
        try:
            conn.sendall(command_bytes)
        except (IOError, ConnectionError) as e:
            print(f"Failed to propagate to replica: {e}. Marking for removal.")
            dead_replicas.append(conn)

    if dead_replicas:
        for conn in dead_replicas:
            remove_replica(conn)