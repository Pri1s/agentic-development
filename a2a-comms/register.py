"""Register a Pi session as an online comms agent."""

from __future__ import annotations

import argparse
import sys

sys.path.insert(0, "/Users/pri/projects/Git/agentic-development/a2a-comms")

import comms


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Register an agent in the comms mailbox")
    parser.add_argument("name", help="agent name/ID to register")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    comms.init_db()
    comms.register(args.name)
    print(f"{args.name} registered and online")


if __name__ == "__main__":
    main()
