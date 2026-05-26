"""Poll one agent's inbox and print pending messages for Pi to read."""

from __future__ import annotations

import argparse
import sys

sys.path.insert(0, "/Users/pri/projects/Git/agentic-development/a2a-comms")

import comms


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Poll pending messages for an agent")
    parser.add_argument("name", help="agent name/ID whose inbox should be polled")
    return parser.parse_args()


def print_message(message: comms.Message) -> None:
    print("--- MESSAGE ---")
    print(f"from: {message['sender_id']}")
    print(f"id: {message['id']}")
    if message["parent_id"]:
        print(f"parent_id: {message['parent_id']}")
    print("body:")
    print(message["body"])
    print("--- END MESSAGE ---")


def main() -> None:
    args = parse_args()
    comms.init_db()
    comms.register(args.name)

    for message in comms.poll(args.name):
        print_message(message)


if __name__ == "__main__":
    main()
