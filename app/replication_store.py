# app/replication_store.py

import threading

REPLICA_CONNECTIONS = []
REPLICA_LOCK = threading.RLock()


def add_replica(connection):
    with REPLICA_LOCK:
        REPLICA_CONNECTIONS.append(connection)


def propagate_to_replicas(parts):
    if not REPLICA_CONNECTIONS:
        return

    resp_command = f"*{len(parts)}\r\n"
    for part in parts:
        part_bytes = part.encode('utf-8')
        resp_command += f"${len(part_bytes)}\r\n"
        resp_command += part + "\r\n"

    command_bytes = resp_command.encode('utf-8')

    dead_replicas = []
    with REPLICA_LOCK:
        for conn in REPLICA_CONNECTIONS:
            try:
                conn.sendall(command_bytes)
            except (IOError, ConnectionError) as e:
                print(f"Failed to propagate to replica: {e}. Marking for removal.")
                dead_replicas.append(conn)


    if dead_replicas:
        with REPLICA_LOCK:
            for conn in dead_replicas:
                if conn in REPLICA_CONNECTIONS:
                    REPLICA_CONNECTIONS.remove(conn)