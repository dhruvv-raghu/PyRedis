# app/rdb_parser.py
import io
import time
import app.storage as storage
from app.storage import DataEntry
import traceback # For debugging

# Opcodes
OPCODE_EXPIRETIME_MS = 0xfc
OPCODE_EXPIRETIME_SEC = 0xfd
OPCODE_SELECTDB = 0xfe
OPCODE_EOF = 0xff
OPCODE_RESIZEDB = 0xfb
OPCODE_AUX = 0xfa

# Value Types
VALUE_TYPE_STRING = 0
# Add others like LIST, HASH etc. later if needed

# Length Encodings (Constants for clarity)
LEN_ENC_6BIT = 0
LEN_ENC_14BIT = 1
LEN_ENC_32BIT = 0b10 # Use binary literal for clarity
LEN_ENC_SPECIAL = 3

class RdbParser:
    def __init__(self, rdb_content_bytes):
        self.file = io.BytesIO(rdb_content_bytes)
        self.expiry_ms = None # Stores pending expiry for the next key-value pair

    def read_bytes(self, num_bytes):
        data = self.file.read(num_bytes)
        if len(data) < num_bytes:
            raise EOFError("Unexpected end of RDB file while reading bytes")
        return data

    def read_byte(self):
        return self.read_bytes(1)[0]

    def read_length_encoded(self):
        """
        Reads a length-prefixed integer used for string lengths or db numbers.
        Returns (length, is_special_format)
        If is_special_format is True, 'length' is the subtype.
        """
        first_byte = self.read_byte()
        enc_type = (first_byte & 0b11000000) >> 6

        if enc_type == LEN_ENC_6BIT:
            # 00xxxxxx: Length is lower 6 bits
            return first_byte & 0b00111111, False
        elif enc_type == LEN_ENC_14BIT:
            # 01xxxxxx yyyyyyyy: Length is ((first_byte & 0x3F) << 8) | next_byte
            next_byte = self.read_byte()
            return ((first_byte & 0b00111111) << 8) | next_byte, False
        elif enc_type == LEN_ENC_32BIT:
            # 10...... ........ ........ ........ ........: Next 4 bytes are length
            length_bytes = self.read_bytes(4)
            return int.from_bytes(length_bytes, 'big'), False
        elif enc_type == LEN_ENC_SPECIAL:
            # 11xxxxxx: Special format, lower 6 bits are subtype
            subtype = first_byte & 0b00111111
            return subtype, True
        else:
             # Should not happen with valid RDB
             raise ValueError("Unknown length encoding type")

    def read_string(self):
        """
        Reads a string value, handling both normal length-prefix
        and special integer encodings. Returns bytes.
        """
        length, is_special = self.read_length_encoded()

        if is_special:
             # Handle integer-as-string encodings (subtype 0, 1, 2)
             if length == 0: # 8-bit integer
                 int_val = int.from_bytes(self.read_bytes(1), 'little', signed=True)
                 return str(int_val).encode('utf-8')
             elif length == 1: # 16-bit integer
                 int_val = int.from_bytes(self.read_bytes(2), 'little', signed=True)
                 return str(int_val).encode('utf-8')
             elif length == 2: # 32-bit integer
                 int_val = int.from_bytes(self.read_bytes(4), 'little', signed=True)
                 return str(int_val).encode('utf-8')
             # Add LZF compression later if needed (subtype 3)
             # elif length == 3:
             #     ... implement LZF decompression ...
             else:
                 raise ValueError(f"Unsupported special encoding subtype: {length}")
        else:
            # Normal string: read 'length' bytes
            return self.read_bytes(length)

    def parse(self):
        # 1. Verify Magic String and Version
        magic = self.read_bytes(5)
        if magic != b"REDIS":
            raise ValueError("Invalid RDB file: Magic string mismatch")
        version_str = self.read_bytes(4).decode('ascii')
        print(f"RDB Version: {version_str}")

        # 2. Parse opcodes until EOF
        while True:
            opcode = self.read_byte()

            if opcode == OPCODE_EOF:
                # Can optionally read and verify the 8-byte checksum here
                # checksum = self.read_bytes(8)
                print("RDB parsing finished.")
                break
            elif opcode == OPCODE_AUX:
                key = self.read_string().decode('utf-8')
                value = self.read_string().decode('utf-8')
                print(f"AUX: {key} = {value}")
            elif opcode == OPCODE_SELECTDB:
                db_num, _ = self.read_length_encoded() # Read db index
                print(f"Selecting DB: {db_num}")
            elif opcode == OPCODE_RESIZEDB:
                db_size, _ = self.read_length_encoded()
                expires_size, _ = self.read_length_encoded()
                print(f"ResizeDB hints: db_size={db_size}, expires_size={expires_size}")
            elif opcode == OPCODE_EXPIRETIME_MS:
                # Read 8-byte millisecond timestamp (little-endian)
                ts_bytes = self.read_bytes(8)
                self.expiry_ms = int.from_bytes(ts_bytes, 'little')
                print(f"Expiry MS set: {self.expiry_ms}")
            elif opcode == OPCODE_EXPIRETIME_SEC:
                # Read 4-byte second timestamp (little-endian)
                ts_bytes = self.read_bytes(4)
                ts_sec = int.from_bytes(ts_bytes, 'little')
                self.expiry_ms = ts_sec * 1000 # Convert to ms
                print(f"Expiry Sec set: {self.expiry_ms}")
            else:
                # Assume it's a Value Type opcode followed by key-value data
                value_type = opcode
                key_bytes = self.read_string() # Key is always string-encoded
                key = key_bytes.decode('utf-8') # Assume keys are UTF-8

                expiry_timestamp_sec = None
                if self.expiry_ms is not None:
                    # Only store if expiry is in the future
                    if self.expiry_ms > time.time() * 1000:
                        expiry_timestamp_sec = self.expiry_ms / 1000.0
                    self.expiry_ms = None # Reset expiry for the next key

                if value_type == VALUE_TYPE_STRING:
                    value_bytes = self.read_string() # Handles normal/special str
                    value = value_bytes.decode('utf-8') # Assume values are UTF-8
                    print(f"Loading String: {key} = {value} (Expiry: {expiry_timestamp_sec})")
                    with storage.DATA_LOCK:
                         storage.DATA_STORE[key] = DataEntry(value, expiry_timestamp_sec)
                # Add handling for other types (LIST, HASH, SET, ZSET) here
                # elif value_type == VALUE_TYPE_LIST:
                #     ... read list ...
                else:
                    # Skip unknown types for now, or raise error
                    print(f"WARN: Unsupported value type: {value_type} for key {key}. Skipping.")
                    # Depending on strictness, you might need to figure out how
                    # to skip the unknown value's bytes based on its encoding.
                    # For now, we assume only strings exist. If other types appear,
                    # the parser might fail later due to misinterpreting data as opcodes.
                    # raise ValueError(f"Unsupported value type: {value_type} for key {key}")


def load_rdb_file(filepath):
    """Loads and parses the RDB file from the given path."""
    try:
        with open(filepath, 'rb') as f:
            content = f.read()
        if not content:
            print("RDB file is empty, starting with empty state.")
            return
        parser = RdbParser(content)
        parser.parse()
        print("RDB file loaded successfully.")
    except FileNotFoundError:
        print("RDB file not found, starting with empty state.")
    except Exception as e:
        print(f"Error loading RDB file: {e}")
        traceback.print_exc() # Print full traceback for errors