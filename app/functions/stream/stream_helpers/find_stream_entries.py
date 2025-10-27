from app.stream_data import RedisStream, StreamID

def find_stream_entries(streams_to_read, count, connection):
    results = []
    for key, id_str in streams_to_read.items():
        entry = storage.get_entry_and_check_type(connection, key, RedisStream)

        if entry is None:
            continue
        stream = entry.value

        start_id = None
        if id_str == '$':
            start_id = stream.last_id
        else:
            start_id = StreamID.from_string(id_str)
            if start_id is None:
                continue

        stream_results = []
        for entry_id, fields_dict in stream.entries:
            if entry_id > start_id:
                stream_results.append((entry_id, fields_dict))
                if len(stream_results) >= count:
                    break

        if stream_results:
            results.append((key, stream_results))
    return results