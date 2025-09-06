import socket


def main():
    print("Logs from your program will appear here!")

    server_socket = socket.create_server(("localhost", 6379), reuse_port=True)
    connection, _ = server_socket.accept() 
    while True:
      res: bytes = connection.recv(4096)
      data: str = res.decode("utf-8")
      
      if 'ping' in data.lower():
          connection.send(b'+PONG\r\n')  


if __name__ == "__main__":
    main()
