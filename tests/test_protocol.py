import asyncio
import importlib
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import websockets

import taskbridge
from pitts.engine import Checkpoint


@pytest.fixture
def harness(monkeypatch):
    monkeypatch.setenv("MODEL_NAME", "offline")
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test-only")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://127.0.0.1:1/v1")
    return importlib.import_module("serve")


def test_protocol(harness, monkeypatch):
    message = SimpleNamespace(
        content="fixture summary",
        tool_calls=None,
        model_dump=lambda **kw: {"role": "assistant", "content": "fixture summary"},
    )
    reply = SimpleNamespace(
        usage=None, choices=[SimpleNamespace(message=message, finish_reason="stop")]
    )

    async def run():
        started = asyncio.Event()

        async def mock(**kwargs):
            if kwargs["messages"][-1]["content"] == "pause":
                started.set()
                await asyncio.Event().wait()
            return reply

        monkeypatch.setattr(harness.client.chat.completions, "create", mock)
        async with websockets.serve(
            lambda ws: taskbridge._session(ws, harness.solve), "127.0.0.1", 0
        ) as server:
            port = server.sockets[0].getsockname()[1]
            for instruction in ("finish", "pause"):
                async with websockets.connect(f"ws://127.0.0.1:{port}") as ws:
                    await ws.send(
                        json.dumps({"type": "task", "instruction": instruction})
                    )
                    if instruction == "pause":
                        await started.wait()
                        await ws.send('{"type":"cancel"}')
                    frame = json.loads(await ws.recv())
                    assert frame["type"] == "done"
                    if instruction == "finish":
                        assert frame["final_message"] == "fixture summary"

    asyncio.run(asyncio.wait_for(run(), 5))


def test_malformed(harness, monkeypatch):
    assert "error" in asyncio.run(
        harness.run_tool(None, {"name": "bash", "arguments": "[]"})
    )
    mock = AsyncMock(return_value=SimpleNamespace(choices=[]))
    monkeypatch.setattr(harness.client.chat.completions, "create", mock)
    with pytest.raises(RuntimeError, match="Missing response"):
        asyncio.run(harness.solve(taskbridge.Session(None, {"instruction": "mock"})))


def test_checkpoint():
    c = Checkpoint("/app/a.json", ["length"], "brief")
    original = b'{"length":1}'
    c.inspect(original)
    assert c.regression(c.inspect(b"{}")).data == original
