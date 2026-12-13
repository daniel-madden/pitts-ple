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


def test_linked_bytes():
    import hashlib

    expected = {OUTPUT: b'{"mass":91}', "/app/table.csv": b"mass\n91\n"}
    calls = [write(v.decode(), k) for k, v in expected.items()]
    calls += [
        tool(
            "checkpoint_pair", primary=OUTPUT, summary="/app/table.csv", fields="mass"
        ),
        write('{"mass":12}'),
        write("bad data", "/app/table.csv"),
    ]
    with harness({"pair": [calls, "complete"]}) as server:
        r = session(server, "pair")
        assert r["files"] == expected
        for k, v in expected.items():
            assert hashlib.sha256(r["files"][k]).digest() == hashlib.sha256(v).digest()


def test_scripted_ablation():
    from tests.support.peqb import generate, run_case, script

    outcomes = []
    for limit in [0, 2]:
        case = generate("series", 9, "repair", repairs=limit)
        with harness({case["instruction"]: script(case)}, limit) as server:
            report = run_case(server, case)
            outcomes.append((report["checks"]["numerical"], report["trace"]["calls"]))
    assert outcomes == [(False, 2), (True, 4)]
