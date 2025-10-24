from app.resp_handler.bulk_string import parse_resp_bulk_string

def parse_resp(data):
    """
    Parses one RESP command from the beginning of `data` (bytes).

    Returns:
        (parsed_value, remaining_data_bytes)

    `parsed_value` can be:
        - A list of bytes (for Arrays)
        - A single bytes object (for Bulk Strings)
        - None (if data is incomplete)

    `remaining_data_bytes` is the data left over after parsing.
    """
    if not data:
        return None, data

    if data.startswith(b'*'):
        try:
            data_first_end= data.index(b'\r\n')
            first_data= data[1:data_first_end]
            rest = data[data_first_end+2:]

            num_args = int(first_data[1:])
        except (ValueError, IndexError):
            return None, data

        args = []
        for _ in range(num_args):
            arg, rest = parse_resp_bulk_string(rest)

            if args is None:
                return None, data

            args.append(arg)
        return args, rest
    else:
        try:
            data_first_end= data.index(b'\r\n')
            first_data= data[1:data_first_end]
            rest = data[data_first_end+2:]

            parts = [p.encode('utf-8') for p in first_data.decode('utf-8').split()]
            return parts, rest
        except (ValueError, IndexError):
            return None, data




