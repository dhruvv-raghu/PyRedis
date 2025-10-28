import time
import app.server_config as server_config
from .master_conn import MasterConnection


def start_replication_handshake():
    master_host = server_config.get_config("master_host")
    master_port = server_config.get_config("master_port")
    my_port = server_config.get_config("port")

    print(f"Slave: Starting handshake with master at {master_host}:{master_port}")

    try:
        master_conn = MasterConnection(master_host, master_port)
        master_conn.connect()

        master_conn.send_command(b"*1\r\n$4\r\nPING\r\n")
        ping_resp = master_conn.read_response()
        if "+PONG" not in ping_resp:
            print("Slave: Failed PING, did not receive PONG.")
            return

        print(f"Slave: Sending REPLCONF listening-port {my_port}...")
        port_str = str(my_port)
        replconf_port_cmd = f"*3\r\n$8\r\nREPLCONF\r\n$14\r\nlistening-port\r\n${len(port_str)}\r\n{port_str}\r\n"
        master_conn.send_command(replconf_port_cmd.encode('utf-8'))
        replconf_resp = master_conn.read_response()
        if "+OK" not in replconf_resp:
            print("Slave: Failed REPLCONF port.")
            return

        print("Slave: Sending REPLCONF capa psync2...")
        replconf_capa_cmd = b"*3\r\n$8\r\nREPLCONF\r\n$4\r\ncapa\r\n$6\r\npsync2\r\n"
        master_conn.send_command(replconf_capa_cmd)
        replconf_resp_2 = master_conn.read_response()
        if "+OK" not in replconf_resp_2:
            print("Slave: Failed REPLCONF capa.")
            return

        print("Slave: Sending PSYNC ? -1...")
        psync_cmd = b"*3\r\n$5\r\nPSYNC\r\n$1\r\n?\r\n$2\r\n-1\r\n"
        master_conn.send_command(psync_cmd)

        psync_resp_line = master_conn.read_response().splitlines()[0]
        if "+FULLRESYNC" not in psync_resp_line:
            print(f"Slave: Failed PSYNC, expected +FULLRESYNC, got: {psync_resp_line}")
            return

        print(f"Slave: Received: {psync_resp_line}")

        master_conn.read_rdb_file()

        print("Slave: Handshake complete. Listening for propagation.")

        master_conn.listen_for_propagation()

    except (ConnectionError, IOError) as e:
        print(f"Slave: Connection to master failed: {e}")
    except Exception as e:
        print(f"Slave: Replication handshake failed: {e}")