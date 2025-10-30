import app.pubsub_store as pubsub_store
from ..registry import register_command


@register_command('publish')
def handle_publish(connection, args):
    if len(args) != 2:
        connection.send(b"-ERR wrong number of arguments for 'publish' command\r\n")
        return

    channel = args[0]
    message = args[1]

    count = pubsub_store.publish(channel, message)

    connection.send(f":{count}\r\n".encode('utf-8'))