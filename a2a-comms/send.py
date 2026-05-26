"""Send one message through the comms mailbox."""

from __future__ import annotations

import argparse
import sys

sys.path.insert(0, "/Users/pri/projects/Git/agentic-development/a2a-comms")

import comms


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send a message through the comms mailbox")
    parser.add_argument("sender", help="sending agent name/ID")
    parser.add_argument("recipient", help="recipient agent name/ID")
    parser.add_argument("body", nargs="+", help="message body; quote it if it contains spaces")
    parser.add_argument("--parent-id", default=None, help="message ID this message replies to")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    body = " ".join(args.body)
    comms.init_db()
    message_id = comms.send(args.sender, args.recipient, body, parent_id=args.parent_id)
    print(message_id)


if __name__ == "__main__":
    main()
