import hashlib
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import HTTPException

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


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, allow_nan=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def journal(c):
    c.execute(
        "CREATE TABLE IF NOT EXISTS seals(kind TEXT,id TEXT,checksum TEXT NOT NULL,PRIMARY KEY(kind,id))"
    )


def save(kind, key, data):
    raw = json.dumps(data, allow_nan=False)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if kind in ("run", "design", "review"):
            journal(c)
            if c.execute(
                "SELECT 1 FROM seals WHERE kind=? AND id=?", (kind, key)
            ).fetchone():
                raise HTTPException(409, "Cannot replace sealed evidence")
            if kind != "run" or data.get("state") != "running":
                c.execute(
                    "INSERT INTO seals VALUES(?,?,?)",
                    (kind, key, digest([kind, key, raw])),
                )
        c.execute(
            "INSERT OR REPLACE INTO records VALUES(?,?,?)",
            (kind, key, raw),
        )
        c.commit()


def records(kind):
    with db() as c:
        c.execute("BEGIN")
        rows = dict(
            c.execute(
                "SELECT id,value FROM records WHERE kind=? ORDER BY rowid DESC", (kind,)
            )
        )
        if kind in ("run", "design", "review"):
            journal(c)
            for key, checksum in c.execute(
                "SELECT id,checksum FROM seals WHERE kind=?", (kind,)
            ):
                if key not in rows or digest([kind, key, rows[key]]) != checksum:
                    raise HTTPException(
                        409,
                        "Evidence integrity failure. Restore a trusted backup before analysis.",
                    )
        return [json.loads(v) for v in rows.values()]


def settings():
    return next(iter(records("settings")), {})


if __name__ == "__main__":
    init()
