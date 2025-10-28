import socket
import threading
import app.functions
from app.client_handler import ClientHandler
import app.server_config as server_config
from app.repl_handler.repl_handler import start_replication_handshake
import app.cli


def handle_client(connection, address):
    client_handler = ClientHandler(connection)

    with connection:
        while True:
            try:
                data = connection.recv(4096)
                if not data:
                    break

                client_handler.process_data(data)

            except (IOError, ConnectionError):
                break

    print(f"Client disconnected: {address}")


def main():
    app.cli.parse_args_and_config()

    port = server_config.get_config("port")
    role = server_config.get_config("role")

    if role == "slave":
        master_host = server_config.get_config("master_host")
        master_port = server_config.get_config("master_port")
        print(f"Starting server in SLAVE mode, replicating {master_host}:{master_port}")

        handshake_thread = threading.Thread(target=start_replication_handshake)
        handshake_thread.daemon = True
        handshake_thread.start()
    else:
        print("Starting server in MASTER mode...")

    print(f"Listening on port {port}...")

    server_socket = socket.create_server(("localhost", port), reuse_port=True)

    while True:
        connection, address = server_config.get_config("server_socket").accept()
        thread = threading.Thread(target=handle_client, args=(connection, address))
        thread.daemon = True
        thread.start()


if __name__ == "__main__":
    main()