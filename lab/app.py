from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import environment, evidence, jobs, package, research, submission, verification
from . import evaluation as ev
from . import storage as s

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
s.init()
assets = s.ROOT / "lab/static"
app.mount("/static", StaticFiles(directory=assets))


@app.middleware("http")
async def local(request: Request, call_next):
    if request.method != "GET" and (
        request.headers.get("x-pitts") != "1"
        or request.headers.get("origin", str(request.base_url).rstrip("/"))
        != str(request.base_url).rstrip("/")
    ):
        return JSONResponse({"detail": "Local requests only"}, 403)
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if (
            not length.isdecimal()
            or len(length) > 5
            or int(length) > 65536
            or "transfer-encoding" in request.headers
        ):
            return JSONResponse({"detail": "Request too large or unbounded"}, 413)
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'none'; object-src 'none'"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Invalid input"}, 422)


@app.get("/")
def index():
    return FileResponse(assets / "index.html")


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
app.include_router(evidence.router)
app.include_router(package.router)
app.include_router(submission.router)
jobs.recover("verification")
app.include_router(verification.router)
