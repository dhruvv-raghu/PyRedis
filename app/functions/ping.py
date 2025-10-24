from app.functions.registry import register_command

@register_command('ping')
def handle_ping(connection, args):
    if not args:
        # PING -> +PONG
        connection.send(b"+PONG\r\n")
    else:
        argument= args[0]
        response= f"${len(argument)}/r/n{argument}\r\n"
        connection.send(response.encode('utf-8'))
