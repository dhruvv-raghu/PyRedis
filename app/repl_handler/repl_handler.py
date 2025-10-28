# app/replication_handler.py

import time
import app.server_config as server_config
from .master_conn import MasterConnection
from app.resp_handler.parser import parse_resp
from app.propagation_handler import apply_propagated_command  # <-- Import new function


def start_replication_handshake():
    master_host = server_config.get_config("master_host")
    master_port = server_config.get_config("master_port")
    my_port = server_config.get_config("port")

    print(f"Slave: Starting handshake with master at {master_host}:{master_port}")

    try:
        master_conn = MasterConnection(master_host, master_port)
        master_conn.connect()

        # --- Handshake Steps 1-5 (Use new MasterConnection methods) ---
        master_conn.send_command(b"*1\r\n$4\r\nPING\r\n")
        ping_resp = master_conn.read_response_line()
        if "+PONG" not in ping_resp:
            print("Slave: Failed PING.")
            return

        port_str = str(my_port)
        replconf_port_cmd = f"*3\r\n$8\r\nREPLCONF\r\n$14\r\nlistening-port\r\n${len(port_str)}\r\n{port_str}\r\n"
        master_conn.send_command(replconf_port_cmd.encode('utf-8'))
        replconf_resp = master_conn.read_response_line()
        if "+OK" not in replconf_resp:
            print("Slave: Failed REPLCONF port.")
            return

        replconf_capa_cmd = b"*3\r\n$8\r\nREPLCONF\r\n$4\r\ncapa\r\n$6\r\npsync2\r\n"
        master_conn.send_command(replconf_capa_cmd)
        replconf_resp_2 = master_conn.read_response_line()
        if "+OK" not in replconf_resp_2:
            print("Slave: Failed REPLCONF capa.")
            return

        psync_cmd = b"*3\r\n$5\r\nPSYNC\r\n$1\r\n?\r\n$2\r\n-1\r\n"
        master_conn.send_command(psync_cmd)

        psync_resp_line = master_conn.read_response_line()
        if "+FULLRESYNC" not in psync_resp_line:
            print(f"Slave: Failed PSYNC, got: {psync_resp_line.strip()}")
            return
        print(f"Slave: Received: {psync_resp_line.strip()}")

        # --- Step 6: Read RDB File (Unchanged) ---
        master_conn.read_rdb_file()

        print("Slave: Handshake complete. Listening for propagation.")

        # --- MODIFIED PROPAGATION LOOP ---
        buffer = b""
        while True:
            # 7. Read raw data using the updated MasterConnection method
            data = master_conn.read_data_for_propagation()
            if not data:
                break

            buffer += data

            while True:
                # 8. Parse one command
                parsed_command, remaining_buffer = parse_resp(buffer)

                if parsed_command is None:
                    break

                buffer = remaining_buffer

                try:
                    parts = [p.decode('utf-8') for p in parsed_command]
                except UnicodeDecodeError:
                    print("Slave: Received invalid UTF-8 from master")
                    continue

                # 9. Handle special REPLCONF GETACK directly
                if parts[0].lower() == 'replconf' and parts[1].lower() == 'getack':
                    master_conn.send_ack()
                    continue

                # 10. Apply the command using the new handler
                apply_propagated_command(parts)

                # 11. Update server config offset (using total bytes read)
                server_config.set_config("slave_processed_offset", master_conn.bytes_processed)

        # --- END OF MODIFIED LOOP ---

    except (ConnectionError, IOError) as e:
        print(f"Slave: Connection to master failed: {e}")
    except Exception as e:
        print(f"Slave: Replication process failed: {e}")