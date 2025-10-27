def format_xread_response(results):

    response = f"*{len(results)}\r\n".encode('utf-8')
    for key, entries in results:
        response += b"*2\r\n"
        response += f"${len(key)}\r\n{key}\r\n".encode('utf-8')
        response += f"*{len(entries)}\r\n".encode('utf-8')

        for entry_id, fields_dict in entries:
            response += b"*2\r\n"
            id_str = str(entry_id)
            response += f"${len(id_str)}\r\n{id_str}\r\n".encode('utf-8')

            num_fields = len(fields_dict) * 2
            response += f"*{num_fields}\r\n".encode('utf-8')
            for k, v in fields_dict.items():
                response += f"${len(k)}\r\n{k}\r\n".encode('utf-8')
                response += f"${len(v)}\r\n{v}\r\n".encode('utf-8')
    return response