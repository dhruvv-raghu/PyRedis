# app/cli.py

import argparse
import app.server_config as server_config


def parse_args_and_config():
    parser = argparse.ArgumentParser(description="A simple Redis-clone server.")

    parser.add_argument(
        "--port",
        type=int,
        default=6379,
        help="The port for the server to listen on (default: 6379)"
    )

    parser.add_argument(
        "--replicaof",
        nargs=2,
        metavar=('HOST', 'PORT'),
        help="Start as a replica of the specified master"
    )

    args = parser.parse_args()
    server_config.set_config("port", args.port)

    if args.replicaof:
        master_host = args.replicaof[0]
        master_port = int(args.replicaof[1])

        server_config.set_config("role", "slave")
        server_config.set_config("master_host", master_host)
        server_config.set_config("master_port", master_port)
    else:
        server_config.set_config("role", "master")