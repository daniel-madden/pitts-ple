"""Local engineering service. No research or competition imports."""

import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from pitts.workstation import (
    MATERIAL_SOURCE,
    MATERIALS,
    OPS,
    SOURCE,
    UNITS,
    Calculation,
    Preview,
    Project,
    analyze,
    reference,
)

from . import storage
from .local_http import invalid, protect
from .local_models import Probe, query

assets = Path(__file__).parent / "studio"


def database():
    storage.HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(storage.HOME / "engineering.db")
    db.execute(
        "CREATE TABLE IF NOT EXISTS projects(id TEXT, revision INTEGER,name TEXT,data TEXT,PRIMARY KEY(id,revision))"
    )
    return closing(db)


def service(extension=None):
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    api.add_exception_handler(RequestValidationError, invalid)
    api.mount("/assets", StaticFiles(directory=assets))

    @api.get("/catalog")
    def catalog():
        return {
            "units": UNITS,
            "materials": MATERIALS,
            "material_source": MATERIAL_SOURCE,
            "source": SOURCE,
            "extensions": [extension] if extension else [],
            "operations": {
                name: (*row[:3], reference(name)) for name, row in OPS.items()
            },
        }

    @api.post("/calculate")
    def calculate(c: Calculation):
        try:
            return c.solve()
        except (KeyError, ValueError):
            raise HTTPException(422, "Check operation and units") from None

    @api.post("/analyze")
    def inspect_scene(p: Project):
        return analyze(p)

    @api.post("/preview")
    def preview(proposal: Preview):
        try:
            return analyze(
                proposal.change.apply(
                    proposal.project, proposal.layer, proposal.identifier
                )
            )
        except ValueError:
            raise HTTPException(422, "Invalid project change or locked layer") from None

    @api.post("/save")
    def save(p: Project):
        with database() as db, db:
            db.execute("BEGIN IMMEDIATE")
            latest = (
                db.execute(
                    "SELECT MAX(revision) FROM projects WHERE id=?", (p.id,)
                ).fetchone()[0]
                or 0
            )
            if latest != p.revision:
                raise HTTPException(409, "Revision changed. Save as a new project.")
            p.revision += 1
            db.execute(
                "INSERT INTO projects VALUES(?,?,?,?)",
                (p.id, p.revision, p.name, p.model_dump_json()),
            )
        return p

    @api.get("/history")
    def history():
        with database() as db:
            return db.execute(
                "SELECT id,revision,name FROM projects ORDER BY rowid DESC"
            ).fetchall()

    @api.get("/open/{key}/{revision}")
    def read(key: str, revision: int):
        with database() as db:
            row = db.execute(
                "SELECT data FROM projects WHERE id=? AND revision=?", (key, revision)
            ).fetchone()
        if not row:
            raise HTTPException(404, "Missing revision")
        return Project.model_validate_json(row[0])

    @api.post("/models")
    async def models(probe: Probe):
        return await query(probe)

    return api


def index():
    return FileResponse(assets / "index.html")


def standalone():
    server = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    protect(server)
    server.get("/")(index)
    server.mount("/studio", service())
    return server
