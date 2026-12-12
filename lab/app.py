from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import environment, jobs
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
    return {"host": environment.inspect(), "settings": s.settings()}


class Settings(BaseModel):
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
