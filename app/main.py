import socket
import threading

import functions
from resp_handler.parser import parse_resp
from functions.registry import COMMANDS, handle_unknown


def handle_client(connection, address):
    buffer = b""
    with connection:
        while True:
          try:
            data = connection.recv(4096)
            if not data:
                break

            buffer += data
            while True:
                parsed_command, remaining_buffer = parse_resp(buffer)

                if parsed_command is None:
                    break

                buffer = remaining_buffer

                try:
                    parts= [p.decode('utf-8') for p in parsed_command]
                except UnicodeDecodeError:
                    connection.send(b"-ERR invalid UTF-8 in command\r\n")
                    continue

                if not parts:
                    continue

                command = parts[0].lower()
                args = parts[1:]

                handler= COMMANDS.get(command, handle_unknown)
                handler(command, args)
          except(IOError, ConnectionResetError):
              break

def main():
    server_socket = socket.create_server(("localhost", 6379), reuse_port=True)
    while True:
        connection, address = server_socket.accept()
        thread= threading.Thread(target=handle_client, args=(connection, address,))
        thread.daemon = True
        thread.start()

if __name__ == "__main__":
    main()
