import sys

def parse_xread_args(args):
    if 'streams' not in [arg.lower() for arg in args]:
        return None, None, "-ERR 'STREAMS' keyword not found"

    count = sys.maxsize
    block_ms= None

    stream_index= -1
    for i, arg in enumerate(args):
        if arg.lower() == 'count':
            if i+1 >= len(args):
                return None, None, "-ERR syntax error"
            try:
                count = int(args[i+1])
                if count < 1:
                    return None, None, "-ERR syntax error"
            except ValueError:
                return None, None, "-ERR value is not an integer or out of range"

        if arg.lower() == 'block':
            if i+1 >= len(args):
                return None, None, "-ERR syntax error"
            try:
                block_ms = int(args[i+1])
                if block_ms < 0:
                    raise ValueError
            except ValueError:
                return None, None, "-ERR timmeout is not a valid integer or out of range"

        if arg.lower() == 'streams':
            stream_index = i
            break

    if stream_index == -1:
        return None, None, "-ERR 'STREAMS' keyword not found or 'BLOCK' without timeout"

    stream_args = args[stream_index+1:]

    if not stream_args:
        return None, None, "-ERR syntax error"

    num_keys = len(stream_args)//2
    if len(stream_args) % 2 != 0:
        return None, None, "-ERR Unbalanced 'STREAMS' key-id list"

    keys = stream_args[:num_keys]
    id_strs= stream_args[num_keys:]

    return dict(zip(keys, id_strs)), count, block_ms, None