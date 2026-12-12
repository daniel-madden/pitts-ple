import json

from tests.support.simulator import OUTPUT, harness, session, tool, write


def test_endpoint():
    first = [
        write("{}"),
        tool("checkpoint_json", path=OUTPUT, fields="volume", source="brief"),
    ]
    scripts = {
        "repair": [first, "finished", [write('{"volume":3}')], "fixed"],
        "mcp": [
            [tool("task_mcp", server="bench", tool="measure", parameters="{}")],
            "done",
        ],
        "restore": [
            [write('{"volume":4}'), first[1], write("{}")],
            "finished",
            "unchanged",
        ],
        "auth": [401],
        "pause": ["stall"],
    }
    with harness(scripts) as server:
        a = session(server, "repair")
        assert a["files"][OUTPUT] == b'{"volume":3}' and a["terminal"] == "done"
        assert a["calls"] == 4 and a["usage"][0]["cache_read_tokens"] == 3
        assert "field:volume" in server.calls["repair"][2]["messages"][-1]["content"]
        b = session(server, "mcp", mcp=True)
        assert b["events"].count("http") == 3 and "17 mm" in json.dumps(
            server.calls["mcp"][-1]
        )
        assert session(server, "restore")["files"][OUTPUT] == b'{"volume":4}'
        assert (
            session(server, "auth")["terminal"] == "error"
            and len(server.calls["auth"]) == 1
        )
        assert session(server, "pause", cancel=True)["terminal"] == "done"
