# app/rdb_parser.py

import io
import time
import app.storage as storage
from app.storage import DataEntry

OPCODE_EXPIRETIME_MS = 0xfc
OPCODE_EXPIRETIME_SEC = 0xfd
OPCODE_SELECTDB = 0xfe
OPCODE_EOF = 0xff
OPCODE_RESIZEDB = 0xfb
OPCODE_AUX = 0xfa
VALUE_TYPE_STRING = 0
LEN_ENC_6BIT = 0
LEN_ENC_14BIT = 1
LEN_ENC_32BIT = 2
LEN_ENC_SPECIAL = 3

class RdbParser:
    def __init__(self, rdb_content_bytes):
        self.file = io.BytesIO(rdb_content_bytes)
        self.expiry_ms = None

    def read_bytes(self, num_bytes):
        data = self.file.read(num_bytes)
        if len(data) < num_bytes:
            raise EOFError("Unexpected end of RDB file")
        return data

    def read_byte(self):
        return self.read_bytes(1)[0]

    def read_length_encoded(self):
        first_byte = self.read_byte()
        enc_type = (first_byte & 0b11000000) >> 6

        if enc_type == LEN_ENC_6BIT:
            return first_byte & 0b00111111
        elif enc_type == LEN_ENC_14BIT:
            next_byte = self.read_byte()
            return ((first_byte & 0b00111111) << 8) | next_byte
        elif enc_type == LEN_ENC_32BIT:
            length_bytes = self.read_bytes(4)

            return int.from_bytes(length_bytes, 'big')
        elif enc_type == LEN_ENC_SPECIAL:
            raise ValueError(f"Unsupported special encoding type: {first_byte & 0b00111111}")
        else:
             raise ValueError("Unknown length encoding")

    def read_string(self):
        length = self.read_length_encoded()
        return self.read_bytes(length)

    def parse(self):
        magic = self.read_bytes(5)
        if magic != b"REDIS":
            raise ValueError("Invalid RDB file: Magic string mismatch")
        version_str = self.read_bytes(4).decode('ascii')
        print(f"RDB Version: {version_str}")

        while True:
            opcode = self.read_byte()

            if opcode == OPCODE_EOF:
                print("RDB parsing finished.")
                break
            elif opcode == OPCODE_AUX:
                key = self.read_string().decode('utf-8')
                value = self.read_string().decode('utf-8')
                print(f"AUX: {key} = {value}")
            elif opcode == OPCODE_SELECTDB:
                db_num = self.read_length_encoded()
                print(f"Selecting DB: {db_num}")
            elif opcode == OPCODE_RESIZEDB:
                db_size = self.read_length_encoded()
                expires_size = self.read_length_encoded()
                print(f"ResizeDB hints: db_size={db_size}, expires_size={expires_size}")
            elif opcode == OPCODE_EXPIRETIME_MS:
                ts_bytes = self.read_bytes(8)
                self.expiry_ms = int.from_bytes(ts_bytes, 'little')
                print(f"Expiry MS set: {self.expiry_ms}")
            elif opcode == OPCODE_EXPIRETIME_SEC:
                ts_bytes = self.read_bytes(4)
                ts_sec = int.from_bytes(ts_bytes, 'little')
                self.expiry_ms = ts_sec * 1000 # Convert to ms
                print(f"Expiry Sec set: {self.expiry_ms}")
            else:
                value_type = opcode
                key_bytes = self.read_string()
                key = key_bytes.decode('utf-8')

                expiry_timestamp = None
                if self.expiry_ms is not None:
                    if self.expiry_ms > time.time() * 1000:
                        expiry_timestamp = self.expiry_ms / 1000.0
                    self.expiry_ms = None

                if value_type == VALUE_TYPE_STRING:
                    value_bytes = self.read_string()
                    value = value_bytes.decode('utf-8')
                    print(f"Loading String: {key} = {value} (Expiry: {expiry_timestamp})")
                    with storage.DATA_LOCK:
                         storage.DATA_STORE[key] = DataEntry(value, expiry_timestamp)
                else:
                    raise ValueError(f"Unsupported value type: {value_type} for key {key}")

def load_rdb_file(filepath):
    try:
        with open(filepath, 'rb') as f:
            content = f.read()
        parser = RdbParser(content)
        parser.parse()
        print("RDB file loaded successfully.")
    except FileNotFoundError:
        print("RDB file not found, starting with empty state.")
    except Exception as e:
        print(f"Error loading RDB file: {e}")