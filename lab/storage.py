import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.getenv("PITTS_HOME", ROOT / ".lab"))
PLE = Path(os.getenv("PLE_ROOT", ROOT.parent / "ple")).resolve()


def db():
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    return closing(sqlite3.connect(HOME / "lab.db"))


def init():
    with db() as c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS records(kind TEXT,id TEXT,value TEXT,PRIMARY KEY(kind,id))"
        )


def save(kind, key, data):
    with db() as c:
        c.execute(
            "INSERT OR REPLACE INTO records VALUES(?,?,?)",
            (kind, key, json.dumps(data, allow_nan=False)),
        )
        c.commit()


def records(kind):
    with db() as c:
        return [
            json.loads(v)
            for (v,) in c.execute(
                "SELECT value FROM records WHERE kind=? ORDER BY rowid DESC", (kind,)
            )
        ]


def settings():
    return next(iter(records("settings")), {})


if __name__ == "__main__":
    init()
