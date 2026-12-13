from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware


def protect(app):
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    app.middleware("http")(local)
    app.add_exception_handler(RequestValidationError, invalid)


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


async def invalid(request, exc):
    return JSONResponse({"detail": "Invalid input"}, 422)
