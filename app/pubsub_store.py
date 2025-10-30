import threading

CHANNELS = {}
PUBSUB_LOCK = threading.RLock()


def subscribe(connection, channels):
    with PUBSUB_LOCK:
        for channel in channels:
            if channel not in CHANNELS:
                CHANNELS[channel] = set()
            CHANNELS[channel].add(connection)


def unsubscribe(connection, channels):
    with PUBSUB_LOCK:
        for channel in channels:
            if channel in CHANNELS:
                CHANNELS[channel].discard(connection)
                if not CHANNELS[channel]:
                    del CHANNELS[channel]


def unsubscribe_all(connection):
    with PUBSUB_LOCK:
        channels_to_remove_from = []
        for channel, connections in CHANNELS.items():
            if connection in connections:
                channels_to_remove_from.append(channel)

        for channel in channels_to_remove_from:
            if channel in CHANNELS:
                CHANNELS[channel].discard(connection)
                if not CHANNELS[channel]:
                    del CHANNELS[channel]


def publish(channel, message):
    message_resp = b"*3\r\n"
    message_resp += b"$7\r\nmessage\r\n"
    message_resp += f"${len(channel)}\r\n{channel}\r\n".encode('utf-8')
    message_resp += f"${len(message)}\r\n{message}\r\n".encode('utf-8')

    dead_conns = []
    count = 0

    with PUBSUB_LOCK:
        if channel not in CHANNELS:
            return 0
        connections = list(CHANNELS[channel])

    for conn in connections:
        try:
            conn.sendall(message_resp)
            count += 1
        except (IOError, ConnectionError) as e:
            print(f"DEBUG: Failed to publish to client, marking as dead: {e}")
            dead_conns.append(conn)

    if dead_conns:
        for conn in dead_conns:
            unsubscribe_all(conn)

    return count