# app/main.py

import socket
import threading
import argparse
import app.functions
from app.client_handler import ClientHandler


def handle_client(connection, address):

    client_handler = ClientHandler(connection)

    with connection:
        while True:
            try:
                data = connection.recv(4096)
                if not data:
                    break
                client_handler.process_data(data)

            except (IOError, ConnectionResetError):
                break


def main():
    parser = argparse.ArgumentParser(description="Redis Clone Prototype")
    parser.add_argument("--port", type=int, default=6379, help="Redis address")

    args = parser.parse_args()
    port = args.port

    server_socket = socket.create_server(("localhost", port), reuse_port=True)

    while True:
        connection, address = server_socket.accept()
        thread = threading.Thread(target=handle_client, args=(connection, address))
        thread.daemon = True
        thread.start()


if __name__ == "__main__":
    main()