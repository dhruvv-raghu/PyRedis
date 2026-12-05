from app.functions.registry import register_command


@register_command('acl')
def handle_acl(connection, args):
    if not args:
        connection.send(b"-ERR wrong number of arguments for 'acl' command\r\n")
        return

    subcommand = args[0].lower()
    if subcommand == 'whoami' and len(args) == 1:
        connection.send(b"$7\r\ndefault\r\n")
        return

    if subcommand == 'getuser' and len(args) == 2:
        if args[1] == 'default':
            connection.send(b"*2\r\n$5\r\nflags\r\n*0\r\n")
        else:
            connection.send(b"$-1\r\n")
        return

    connection.send(b"-ERR unknown subcommand or wrong number of arguments for 'acl'\r\n")
