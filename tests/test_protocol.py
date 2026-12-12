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


def test_retry_budget(harness, monkeypatch):
    from unittest.mock import Mock

    async def run():
        session = Mock(log=AsyncMock(), time_left=lambda: 600)
        sleep = AsyncMock()
        monkeypatch.setattr(harness.asyncio, "sleep", sleep)
        waits = iter(harness.RETRY_WAITS)
        assert not await harness.recover(
            session, [], SimpleNamespace(status_code=401), iter([1]), 240
        )
        for wait in harness.RETRY_WAITS:
            assert await harness.recover(
                session, [], SimpleNamespace(status_code=429), waits, 240
            )
            sleep.assert_awaited_with(wait)
        assert not await harness.recover(
            session, [], SimpleNamespace(status_code=503), waits, 240
        )
        session.time_left = lambda: 210
        assert not await harness.recover(
            session, [], SimpleNamespace(status_code=503), iter([1]), 240
        )
        messages = [
            {"role": "user", "content": "mandatory 2 mm per A"},
            {"role": "tool", "content": "x" * 4000},
        ]
        assert await harness.shorten(session, messages)
        assert (
            messages[0]["content"] == "mandatory 2 mm per A"
            and "cut" in messages[1]["content"]
        )
        assert not await harness.shorten(session, messages)

    asyncio.run(run())


def test_tools(harness):
    class Session:
        checkpoint = None

        def __init__(self):
            self.clients = {}

        async def exec(self, command):
            return {"output": "pwd", "exit_code": 0}

        async def read_file(self, path):
            return b'{"value":2}'

        async def write_file(self, path, content):
            return len(content)

    async def run():
        session = Session()

        async def call(name, **args):
            return await harness.run_tool(
                session, {"name": name, "arguments": json.dumps(args)}
            )

        assert "pwd" in await call("bash", command="pwd")
        assert "value" in await call("read_file", path="/app/x")
        assert "wrote" in await call("write_file", path="/app/a", content="x")
        assert "error" in await call("unexpected")
        assert "error" in await call("task_mcp", server="absent")
        for path in ("relative", "/app/../b.json", "/app/a.txt"):
            assert "error" in await call("checkpoint_json", path=path)
        assert "[]" in await call(
            "checkpoint_json", path="/app/a.json", fields="value", source="brief"
        )
        assert "error" in await call(
            "checkpoint_json", path="/app/b.json", fields="value", source="brief"
        )

    asyncio.run(run())


def test_restore_failure():
    from pitts.engine import LinkedSnapshot

    async def run():
        files = {"/app/a.json": b'{"a":7}', "/app/b.csv": b"a\n7"}
        original = files.copy()
        pair = LinkedSnapshot(*files.keys(), ["a"])
        session = SimpleNamespace(
            read_file=AsyncMock(side_effect=files.__getitem__),
            write_file=AsyncMock(side_effect=files.__setitem__),
            cancelled=asyncio.Event(),
        )
        assert await pair.capture(session)
        files.clear()
        await pair.restore(session)
        assert files == original
        files["/app/b.csv"] = b"a\n2"
        assert not await pair.capture(session)
        session.write_file = AsyncMock(side_effect=[1, OSError("simulated full disk")])
        with pytest.raises(OSError):
            await pair.restore(session)
        session.cancelled.set()
        with pytest.raises(InterruptedError):
            await pair.restore(session)

    asyncio.run(run())


def test_context_and_cache(harness, monkeypatch):
    text = "required mm" + "-" * 40000 + "source: rev B"
    clipped = harness.clip(text)
    assert (
        clipped.startswith("required mm")
        and clipped.endswith("rev B")
        and "cut" in clipped
    )
    monkeypatch.setattr(harness, "CACHE_MARK", True)
    turns = [{"role": "system", "content": "m"}, {"role": "assistant", "content": None}]
    marked = harness.marked(turns)
    assert (
        marked[0]["content"][0]["text"] == "m"
        and marked[1]["cache_control"]["type"] == "ephemeral"
    )
    assert turns[0]["content"] == "m" and "cache_control" not in turns[1]


def test_conversation_edges(harness, monkeypatch):
    async def run():
        session = taskbridge.Session(None, {"instruction": "fixture"})
        session.cancelled.set()
        assert await harness.solve(session) == ""
        session.cancelled.clear()
        session.time_left = lambda: 1
        create = AsyncMock(side_effect=asyncio.TimeoutError)
        monkeypatch.setattr(harness.client.chat.completions, "create", create)
        assert await harness.solve(session) == ""
        assert (
            create.call_count == 1 and create.call_args.kwargs["tool_choice"] == "none"
        )
        msg = SimpleNamespace(content="", tool_calls=[], model_dump=lambda **kw: {})
        create = AsyncMock(
            return_value=SimpleNamespace(
                choices=[SimpleNamespace(message=msg, finish_reason="stop")]
            )
        )
        monkeypatch.setattr(harness.client.chat.completions, "create", create)
        session.time_left = lambda: None
        assert await harness.solve(session) == ""
        assert create.call_count == harness.MAX_NUDGES + 1

    asyncio.run(run())


def test_pair_guards():
    from pitts.engine import LinkedSnapshot

    for bad in ("../a.json", "/app/../a.json", "/app/a.csv"):
        with pytest.raises(ValueError):
            LinkedSnapshot(bad, "/app/summary.csv", ["cost"])
    with pytest.raises(ValueError):
        LinkedSnapshot("/app/cost.json", "/app/s.csv", [])
    pair = LinkedSnapshot("/app/cost.json", "/app/s.csv", ["cost"])
    for data in [
        (b"x", b""),
        (b'{"cost":4}', b"cost,cost\n4,5"),
        (b"{}", b"cost\n3"),
        (b"{}", b"x" * 2000001),
    ]:
        assert not pair.consistent(data)
    with pytest.raises(ValueError):
        asyncio.run(pair.restore(None))
