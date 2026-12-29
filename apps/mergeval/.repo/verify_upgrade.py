"""Compare the drained pilot backup with its migrated database before admitting work."""

import argparse
import sqlite3
from contextlib import closing
from itertools import zip_longest
from pathlib import Path

FIELDS = (
    "id,lane,policy,live,number,head,actor,feedback,evidence,attempts,created,"
    "state,active,reason,base,candidate,tree,run,result"
)


def open_queue(path):
    return sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)


def verify(before, after):
    if before.samefile(after):
        raise SystemExit("Expected two independent databases")
    with closing(open_queue(before)) as old, closing(open_queue(after)) as new:
        for db in (old, new):
            db.execute("BEGIN")
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise SystemExit("Database integrity check failed")
            if db.execute("SELECT 1 FROM queue WHERE active LIMIT 1").fetchone():
                raise SystemExit("Queue is not drained")
        if new.execute("SELECT 1 FROM permits LIMIT 1").fetchone():
            raise SystemExit("Unexpected dispatch history on first migration")
        if new.execute("""SELECT 1 FROM queue WHERE started IS NOT created
                OR preview IS NOT NULL OR predecessor IS NOT NULL
                OR preview_run IS NOT NULL LIMIT 1""").fetchone():
            raise SystemExit("Unexpected migration metadata")
        query = f"SELECT {FIELDS} FROM queue ORDER BY id"
        count = 0
        for previous, current in zip_longest(old.execute(query), new.execute(query)):
            if previous != current:
                raise SystemExit("Queue history changed")
            count += 1
        if not count:
            raise SystemExit("No pilot history found")
        return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    print("Verified historical jobs", verify(args.before, args.after))
