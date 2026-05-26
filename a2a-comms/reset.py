"""Development helper: delete the local mailbox and recreate empty tables."""

from pathlib import Path
import sys

sys.path.insert(0, "/Users/pri/projects/Git/agentic-development/a2a-comms")

import comms


def main() -> None:
    db_path = comms.DB_PATH
    for path in [db_path, Path(str(db_path) + "-wal"), Path(str(db_path) + "-shm")]:
        try:
            path.unlink()
            print(f"deleted {path}")
        except FileNotFoundError:
            pass
    comms.init_db()
    print(f"created empty mailbox at {db_path}")


if __name__ == "__main__":
    main()
