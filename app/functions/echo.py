from app.functions.registry import register_command

@register_command('echo')
def handle_echo(connection, args):
    """

    :param connection: Takes in connection object
    :param args: Arguments passed to the command
    :return: Send argument back as RESP String
    """

    if len(args) != 1:
        connection.send(b"-ERR wrong number of arguments for 'echo' command\r\n")
        return

    argument = args[0]
    response = f"${len(argument)}/r/n{argument}/r/n"
    connection.send(response.encode('utf-8'))


