import socket
import threading

def handle_client(connection, address):
    with connection:
        while True:
            data = connection.recv(4096)
            if not data:
                break
            res= data.decode('utf-8')

            if 'ping' in res.lower():
                connection.send(b'+PONG\r\n')
def main():
    print("Logs from your program will appear here!")
    
    
    server_socket = socket.create_server(("localhost", 6379), reuse_port=True)
    while True:
        connection, address = server_socket.accept()
        thread= threading.Thread(target=handle_client, args=(connection, address,))
        thread.daemon = True
        thread.start()

if __name__ == "__main__":
    main()
