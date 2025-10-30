import threading

CHANNELS = {}
PUBSUB_LOCK = threading.RLock()


def subscribe(connection, channels):
    with PUBSUB_LOCK:
        for channel in channels:
            if channel not in CHANNELS:
                CHANNELS[channel] = set()
            CHANNELS[channel].add(connection)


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