"""Mark a comms agent offline."""

from __future__ import annotations

import argparse
import sys

sys.path.insert(0, "/Users/pri/projects/Git/agentic-development/a2a-comms")

import comms


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Unregister an agent from the comms mailbox")
    parser.add_argument("name", help="agent name/ID to mark offline")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    comms.init_db()
    comms.unregister(args.name)
    print(f"{args.name} unregistered and offline")


if __name__ == "__main__":
    main()
