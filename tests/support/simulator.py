"""Only synthetic data. No protocol request is forwarded to the host."""

import base64
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from websockets.sync.client import connect

from . import protocol as wire

ROOT = Path(__file__).resolve().parents[2]
URL = "http://127.0.0.1:8000/mcp/"
OUTPUT = "/app/result.json"


def tool(name, **args):
    return {
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(args)},
    }


def write(data, path=OUTPUT):
    return tool("write_file", path=path, content=data)


def encode(data):
    return base64.b64encode(data).decode()


class Gateway(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = request["messages"][1]["content"]
        script = self.server.scripts.get(prompt)
        if (
            self.path != "/v1/chat/completions"
            or request.get("model") != "scripted"
            or self.headers.get("Authorization") != "Bearer synthetic"
            or not script
        ):
            step = 403
        else:
            self.server.calls[prompt].append(request)
            step = script.pop(0)
        if step == "drop":
            return
        if step == "stall":
            self.server.finished.wait(10)
            return
        code = step if isinstance(step, int) else 200
        if isinstance(step, list):
            message = {
                "content": None,
                "tool_calls": [{"id": f"t{i}", **t} for i, t in enumerate(step)],
            }
        else:
            message = {"content": step}
        doc = {
            "id": "fixture",
            "model": "scripted",
            "created": 1,
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "tool_calls" if isinstance(step, list) else "stop",
                    "message": {"role": "assistant", **message},
                }
            ],
            "usage": {
                "prompt_tokens": 16,
                "completion_tokens": 4,
                "total_tokens": 20,
                "prompt_tokens_details": {"cached_tokens": 3},
            },
        }
        if code != 200:
            doc = {"error": {"message": "invalid configuration", "type": "fixture"}}
        if isinstance(step, dict):
            doc = step
        body = step if isinstance(step, bytes) else json.dumps(doc).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


# Start the real solve loop and bridge in a separate interpreter bound only to loopback.
BOOT = """
import asyncio,resource
resource.setrlimit(resource.RLIMIT_CPU,(40,45))
resource.setrlimit(resource.RLIMIT_FSIZE,(16000000,16000000))
resource.setrlimit(resource.RLIMIT_AS,(1500000000,1500000000))
import os
if os.environ.get("VV_COVER"):
 import signal,coverage
 cov=coverage.Coverage(branch=True,include=["*/serve.py","*/taskbridge.py","*/pitts/engine.py"])
 cov.start()
 def finish(*args):
  cov.stop()
  cov.save()
  raise SystemExit
 signal.signal(signal.SIGTERM,finish)
import websockets,serve,taskbridge
async def main():
 async with websockets.serve(lambda ws:taskbridge._session(ws,serve.solve),'127.0.0.1',0,max_size=16777216) as server:
  print(server.sockets[0].getsockname()[1],flush=True)
  await asyncio.Future()
asyncio.run(main())
"""


@contextmanager
def harness(scripts, repairs=2):
    with (
        tempfile.TemporaryDirectory() as temp,
        ThreadingHTTPServer(("127.0.0.1", 0), Gateway) as server,
    ):
        server.finished = threading.Event()
        server.scripts = {k: list(v) for k, v in scripts.items()}
        server.calls = {k: [] for k in scripts}
        for name in ("serve.py", "taskbridge.py", "pitts/engine.py"):
            dest = Path(temp) / name
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(ROOT / name, dest)
        thread = threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
        )
        thread.start()
        start = time.monotonic()
        env = {
            "HOME": temp,
            "TMPDIR": temp,
            "MODEL_NAME": "scripted",
            "OPENAI_API_KEY": "synthetic",
            "OPENAI_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
            "PITTS_REPAIRS": str(repairs),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        if "coverage" in sys.modules and sys.modules["coverage"].Coverage.current():
            env["VV_COVER"] = "1"
        with subprocess.Popen(
            [sys.executable, "-s", "-c", BOOT],
            cwd=temp,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as child:
            try:
                import select

                if not select.select([child.stdout], [], [], 30)[0]:
                    raise TimeoutError("harness startup")
                server.ws = int(child.stdout.readline())
                server.startup = time.monotonic() - start
                server.pid = child.pid
                yield server
            finally:
                server.finished.set()
                child.terminate()
                try:
                    child.wait(3)
                except subprocess.TimeoutExpired:
                    child.kill()
                server.shutdown()
                thread.join(1)
        if "VV_COVER" in env:
            from coverage import Coverage, CoverageData

            data = CoverageData(basename=str(Path(temp) / ".coverage"))
            data.read()

            def remap(path):
                rel = Path(path).relative_to(temp)
                if (
                    rel.as_posix()
                    not in ("taskbridge.py", "pitts/engine.py", "serve.py")
                    or (ROOT / rel).read_bytes() != Path(path).read_bytes()
                ):
                    raise ValueError("source mismatch")
                return str(ROOT / rel)

            Coverage.current().get_data().update(data, map_path=remap)


def respond(req, files, servers):
    kind = req["type"]
    if kind == "exec":
        if req["command"] != "pwd":
            raise PermissionError
        return {
            "exit_code": 0,
            "output": "/app\n",
            "timed_out": False,
            "truncated": False,
        }
    if kind == "http":
        if not wire.mcp_allows(req["url"], servers) or req["method"] != "POST":
            raise PermissionError
        rpc = json.loads(req["body"])
        answers = {
            "initialize": {
                "protocolVersion": "2025-06-18",
                "capabilities": {"tools": {}},
            },
            "notifications/initialized": {},
            "tools/list": {
                "tools": [{"name": "measure", "inputSchema": {"type": "object"}}]
            },
            "tools/call": {"content": [{"type": "text", "text": "17 mm"}]},
        }
        if rpc["method"] == "tools/call" and rpc["params"]["name"] != "measure":
            raise PermissionError
        body = json.dumps(
            {"jsonrpc": "2.0", "id": rpc.get("id"), "result": answers[rpc["method"]]}
        ).encode()
        return {
            "status": 200,
            "headers": {"Content-Type": "application/json"},
            "body_b64": encode(body),
            "truncated": False,
        }
    path = req["path"]
    if (
        not path.startswith("/app/")
        or "/" in path[5:]
        or path[5:] in ("", ".", "..")
        or "\\" in path
    ):
        raise PermissionError
    if kind == "read_file":
        data = files[path]
        return {"content_b64": encode(data), "size": len(data), "truncated": False}
    if kind != "write_file":
        raise ValueError
    data = (files.get(path, b"") if req["append"] else b"") + req["content"]
    if len(data) > 1_000_000:
        raise PermissionError
    files[path] = data
    return {"size": len(data)}


def session(
    server,
    prompt,
    inputs=None,
    mcp=False,
    cancel=False,
    seconds=15,
    budget=64,
    emit=lambda x: None,
):
    servers = (
        [{"name": "bench", "url": URL, "transport": "streamable-http"}] if mcp else []
    )
    files = dict(inputs or {})
    result = {
        "events": [],
        "files": files,
        "usage": [],
        "blocked": 0,
        "startup": server.startup,
    }
    ids = set()
    start = time.monotonic()

    def event(e):
        result["events"].append(e)
        emit(e)

    with connect(
        f"ws://127.0.0.1:{server.ws}",
        proxy=None,
        max_size=wire.MAX_FRAME_BYTES,
        close_timeout=1,
    ) as ws:

        def send(frame):
            ws.send(json.dumps(frame))

        send(
            wire.task_message(
                session="synthetic",
                instruction=prompt,
                workdir="/app",
                agent_timeout_sec=600,
                mcp_servers=servers,
            )
        )
        event("task")
        if cancel:
            while not server.calls[prompt] and time.monotonic() - start < 2:
                time.sleep(0.01)
            send({"type": "cancel", "reason": "timeout"})
            event("cancel")
        for _ in range(256):
            try:
                frame = wire.parse_frame(
                    ws.recv(timeout=max(0.01, seconds - time.monotonic() + start))
                )
            except TimeoutError:
                send({"type": "cancel", "reason": "timeout"})
                event("timeout")
                frame = wire.parse_frame(ws.recv(timeout=wire.CANCEL_GRACE_SEC))
            kind = frame["type"]
            event(kind)
            if kind in wire.ENDS:
                result.update(
                    terminal=kind,
                    seconds=time.monotonic() - start,
                    tools=len(ids),
                    calls=len(server.calls[prompt]),
                )
                return result
            if kind == "log":
                continue
            if kind == "usage":
                result["usage"].append(wire.check_usage(frame))
                continue
            req = wire.check_request(frame)
            rid = req["id"]
            if rid in ids:
                raise ValueError("duplicate request")
            ids.add(rid)
            if len(ids) > budget:
                send({"type": "cancel", "reason": "operation budget"})
                event("budget")
                continue
            try:
                response = respond(req, files, servers)
                send({"type": "result", "id": rid, "ok": True, **response})
            except (PermissionError, KeyError):
                result["blocked"] += 1
                event("denied")
                send(wire.error_result(rid, "unsupported or inaccessible"))
    raise RuntimeError("event budget exhausted")
