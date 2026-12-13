from typing import Literal

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr

from . import environment, jobs, research, studio, submission, verification
from . import evaluation as ev
from . import storage as s
from .local_http import protect

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

s.init()
assets = s.ROOT / "lab/static"
app.mount("/static", StaticFiles(directory=assets))


protect(app)
app.mount(
    "/studio",
    studio.service(
        {
            "id": "ple",
            "version": "1",
            "core": 1,
            "views": {
                "Research": "/static/index.html#research",
                "Competition": "/static/index.html#competition",
            },
            "permissions": [
                "local records",
                "explicit evaluator and dataset operations",
            ],
            "license": "Apache-2.0",
            "installed": True,
            "dependencies": ["VVQL", "PLE kit for official operations"],
            "platforms": ["Linux"],
            "network": "explicit probes, dataset and evaluation only",
        }
    ),
)


@app.get("/")
def index():
    return studio.index()


@app.get("/api/status")
def status():
    return {
        "host": environment.inspect(),
        "settings": s.settings(),
        **ev.catalog(),
        "dataset": "Authorized" if ev.verified else "Unverified",
        "canProbe": bool(ev.local(s.settings())),
    }


class Settings(BaseModel, extra="forbid"):
    mode: Literal["offline", "self-hosted", "personal", "sponsored"] = "offline"
    agent_port: int = Field(8090, ge=1024, le=65535)
    judge_port: int = Field(8090, ge=1024, le=65535)
    agent: str = Field(default="", pattern=r"^[\w./:+-]{0,128}$")
    judge: str = Field(default="", pattern=r"^[\w./:+-]{0,128}$")


@app.post("/api/settings")
def configure(data: Settings):
    s.save("settings", "local", data.model_dump())
    return "Settings saved"


jobs.recover()


@app.get("/api/runs")
def history():
    return s.records("run")


@app.post("/api/demo")
def demo(limit: int = 2):
    if not 0 <= limit <= 5:
        return JSONResponse({"detail": "Use 0–5 repairs"}, 422)
    return jobs.demo(limit)


@app.post("/api/cancel/{key}")
def cancel(key: str):
    return jobs.cancel(key)


class Access(BaseModel):
    token: SecretStr = SecretStr("")


@app.post("/api/access")
def access(data: Access):
    return ev.verify(data.token.get_secret_value())


@app.post("/api/probe")
def probe():
    return ev.probe()


@app.post("/api/plan")
def preview(data: ev.Plan):
    args, blocked = ev.plan(data)
    return {"command": args, "blocked": blocked}


@app.post("/api/execute")
def execute(data: ev.Plan):
    return ev.execute(data)


app.include_router(research.router)
app.include_router(submission.router)
jobs.recover("verification")
app.include_router(verification.router)
