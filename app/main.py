# app/main.py

import socket
import threading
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
    server_socket = socket.create_server(("localhost", 6379), reuse_port=True)

    while True:
        connection, address = server_socket.accept()
        thread = threading.Thread(target=handle_client, args=(connection, address))
        thread.daemon = True
        thread.start()


if __name__ == "__main__":
    main()