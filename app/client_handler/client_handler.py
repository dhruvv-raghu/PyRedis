import app.storage as storage
from app.resp_handler.parser import parse_resp
from app.functions.registry import COMMANDS, handle_unknown
from .mock_conn import MockConnection
import app.server_config as server_config
import app.replication_store as replication_store
import app.pubsub_store as pubsub_store

WRITE_COMMANDS = {'set', 'incr', 'lpush', 'rpush', 'lpop', 'xadd'}
PUBSUB_ALLOWED_COMMANDS = {'subscribe', 'unsubscribe', 'psubscribe', 'punsubscribe', 'ping', 'quit'}


class ClientHandler:
    def __init__(self, connection):
        self.connection = connection
        self.buffer = b""
        self.in_transaction = False
        self.transaction_queue = []
        self.is_in_pubsub_mode = False
        self.subscribed_channels = set()

    def process_data(self, data):
        self.buffer += data
        while True:
            parsed_command, remaining_buffer = parse_resp(self.buffer)
            if parsed_command is None:
                break
            self.buffer = remaining_buffer
            try:
                parts = [p.decode('utf-8') for p in parsed_command]
            except UnicodeDecodeError:
                self.connection.send(b"-ERR invalid UTF-8 in command\r\n")
                continue
            if not parts:
                continue
            self.handle_command(parts)

    def handle_command(self, parts):
        command_name = parts[0].lower()
        args = parts[1:]

        if self.is_in_pubsub_mode and command_name not in PUBSUB_ALLOWED_COMMANDS:
            err_msg = f"-ERR Can't execute '{command_name}': only (P|S)SUBSCRIBE / (P|S)UNSUBSCRIBE / PING / QUIT are allowed in this context\r\n"
            self.connection.send(err_msg.encode('utf-8'))
            return

        if command_name == 'subscribe':
            self.handle_subscribe(args)
            return

        if command_name == 'unsubscribe':
            self.handle_unsubscribe(args)
            return

        if self.is_in_pubsub_mode and command_name == 'ping':
            self.handle_pubsub_ping(args)
            return

        if command_name == 'replconf' and len(args) >= 2 and args[0].lower() == 'ack':
            try:
                offset = int(args[1])
                replication_store.update_replica_offset(self.connection, offset)
                return
            except (ValueError, IndexError):
                self.connection.send(b"-ERR invalid arguments for REPLCONF ACK\r\n")
                return

        if command_name == 'multi':
            if self.in_transaction:
                self.connection.send(b"-ERR MULTI calls can not be nested\r\n")
                return
            self.in_transaction = True
            self.transaction_queue = []
            self.connection.send(b"+OK\r\n")
            return

        if command_name == 'discard':
            if not self.in_transaction:
                self.connection.send(b"-ERR DISCARD without MULTI\r\n")
                return
            self.in_transaction = False
            self.transaction_queue = []
            self.connection.send(b"+OK\r\n")
            return

        if command_name == 'exec':
            if not self.in_transaction:
                self.connection.send(b"-ERR EXEC without MULTI\r\n")
                return
            self.execute_transaction()
            return

        handler = COMMANDS.get(command_name, handle_unknown)

        if self.in_transaction:
            self.transaction_queue.append((handler, args, parts))
            self.connection.send(b"+QUEUED\r\n")
        else:
            try:
                handler(self.connection, args)
                if command_name in WRITE_COMMANDS and server_config.get_config("role") == "master":
                    replication_store.propagate_to_replicas(parts)
            except Exception as e:
                print(f"Error executing command {command_name}: {e}")
                self.connection.send(f"-ERR {e}\r\n".encode('utf-8'))

    def handle_subscribe(self, channels):
        if not channels:
            self.connection.send(b"-ERR wrong number of arguments for 'subscribe' command\r\n")
            return

        self.is_in_pubsub_mode = True

        new_channels = [ch for ch in channels if ch not in self.subscribed_channels]

        pubsub_store.subscribe(self.connection, new_channels)
        self.subscribed_channels.update(new_channels)

        for channel in channels:
            resp = b"*3\r\n"
            resp += b"$9\r\nsubscribe\r\n"
            resp += f"${len(channel)}\r\n{channel}\r\n".encode('utf-8')
            resp += f":{len(self.subscribed_channels)}\r\n".encode('utf-8')
            self.connection.send(resp)

    def handle_unsubscribe(self, channels):
        if not self.is_in_pubsub_mode:
            self.connection.send(b"-ERR 'unsubscribe' without 'subscribe'\r\n")
            return

        if not channels:
            channels_to_unsub = list(self.subscribed_channels)
        else:
            channels_to_unsub = [ch for ch in channels if ch in self.subscribed_channels]

        if not channels_to_unsub and not channels:
            resp = b"*3\r\n$11\r\nunsubscribe\r\n$-1\r\n:0\r\n"
            self.connection.send(resp)
            return

        pubsub_store.unsubscribe(self.connection, channels_to_unsub)
        self.subscribed_channels.difference_update(channels_to_unsub)

        for channel in channels_to_unsub:
            resp = b"*3\r\n"
            resp += b"$11\r\nunsubscribe\r\n"
            resp += f"${len(channel)}\r\n{channel}\r\n".encode('utf-8')
            resp += f":{len(self.subscribed_channels)}\r\n".encode('utf-8')
            self.connection.send(resp)

        if not self.subscribed_channels:
            self.is_in_pubsub_mode = False

    def handle_pubsub_ping(self, args):

        reply_msg = b""  # Default second element is empty string
        if args:
            reply_msg = args[0].encode('utf-8')

        resp = b"*2\r\n"
        resp += b"$4\r\npong\r\n"  # Element 0 is always "pong"
        resp += f"${len(reply_msg)}\r\n".encode('utf-8')  # Element 1 is "" or the arg
        resp += reply_msg + b"\r\n"
        self.connection.send(resp)

    def execute_transaction(self):
        self.in_transaction = False
        queued_commands = self.transaction_queue
        self.transaction_queue = []

        mock_conn = MockConnection()

        with storage.DATA_LOCK:
            for cmd_handler, cmd_args, original_parts in queued_commands:
                try:
                    cmd_handler(mock_conn, cmd_args)
                    cmd_name = original_parts[0].lower()
                    if cmd_name in WRITE_COMMANDS and server_config.get_config("role") == "master":
                        replication_store.propagate_to_replicas(original_parts)
                except Exception as e:
                    mock_conn.send(f"-ERR {e}\r\n".encode('utf-8'))

        replies = mock_conn.get_replies()
        response = f"*{len(replies)}\r\n".encode('utf-8')
        response += b"".join(replies)
        self.connection.send(response)