import socket
import app.server_config as server_config

class MasterConnection:
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.buffer = b""

    def connect(self):
        self.sock.connect((self.host, self.port))

    def send_command(self, command):
        self.sock.sendall(command)

    def read_response(self, bytes_to_read=1024):
        data= self.sock.recv(bytes_to_read)
        if not data:
            raise ConnectionError("Master connection closed")
        return data.decode("utf-8")

    def read_rdb_file(self):
        header_data = b""
        while b"\r\n" not in header_data:
           chunk= self.sock.recv(1)
           if not chunk:
               raise ConnectionError("Connection lost while reading RDB header")
           header_data += chunk

        header_line, remaining_data  = header_data.split(b"\r\n", 1)

        if not header_line.startswith(b"$"):
            raise IOError(f"Invalid RDB header received: {header_line[:50]}")

        rdb_length = int(header_line[1:])

        rdb_content = [remaining_data]
        bytes_read= len(remaining_data)

        while bytes_read< rdb_length:
            chunk= self.sock.recv(min(4096, rdb_length - bytes_read))
            if not chunk:
                raise ConnectionError("Connection lost while reading RDB file")
            rdb_content.append(chunk)
            bytes_read+= len(chunk)


    def listen_for_propogation(self):
        while True:
            propagated_cmd = self.read_response(4096)
            if not propagated_cmd:
                break

            print(f"Slave: Received propagated command: {propagated_cmd.strip()}")

            if "REPLCONF" in propagated_cmd.upper() and "GETACK" in propagated_cmd.upper():
                print("Slave: Master requested ACK, sending...")
                offset = server_config.get_config("master_repl_offset")  # You'd update this
                offset_str = str(offset)
                ack_cmd = f"*3\r\n$8\r\nREPLCONF\r\n$3\r\nACK\r\n${len(offset_str)}\r\n{offset_str}\r\n"
                self.send_command(ack_cmd.encode('utf-8'))

