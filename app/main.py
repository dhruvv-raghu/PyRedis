# app/main.py

import socket
import threading
import argparse
import app.functions
from app.client_handler import ClientHandler
import app.server_config as server_config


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
    parser.add_argument("--replicaof", nargs=2, metavar=("HOST", "PORT"),help="start as a slave of specified master")


    args = parser.parse_args()
    port = args.port

    server_config.set_config("port", port)
    if args.replicaof:
        master_host = args.replicaof[0]
        master_port = int(args.replicaof[1])

        server_config.set_config("role", "slave")
        server_config.set_config("master_host", master_host)
        server_config.set_config("master_port", master_port)
    else:
        server_config.set_config("role", "master")

    server_socket = socket.create_server(("localhost", port), reuse_port=True)

    while True:
        connection, address = server_socket.accept()
        thread = threading.Thread(target=handle_client, args=(connection, address))
        thread.daemon = True
        thread.start()


if __name__ == "__main__":
    main()