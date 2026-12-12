import pytest

from tests.support import protocol as p
from tests.support.simulator import encode


@pytest.mark.parametrize("value", [0, 1, 2**53 - 2, 2**53 - 1, None, 1.0])
def test_counts(value):
    assert p.check_usage({"input_tokens": value})["input_tokens"] == (value or 0)


@pytest.mark.parametrize("bad", [True, -1, 2**53, 1.1, "1", float("inf"), float("nan")])
def test_bad_usage(bad):
    with pytest.raises(p.ProtocolError):
        p.check_usage({"output_tokens": bad})


@pytest.mark.parametrize("bad", [None, "", 0, True, "a" * 129, "\ud800"])
def test_identifier(bad):
    with pytest.raises(p.ProtocolError):
        p.check_request({"type": "read_file", "path": "x", "id": bad})


@pytest.mark.parametrize("bad", [None, "", 0, "a\0b", "\ud800"])
def test_path(bad):
    with pytest.raises(p.ProtocolError):
        p.check_request({"type": "read_file", "path": bad, "id": "x"})


def test_frames():
    for raw in [
        b"binary",
        "{",
        "[]",
        '{"type":"mystery"}',
        '{"type":"usage","input_tokens":NaN}',
    ]:
        with pytest.raises(p.ProtocolError):
            p.parse_frame(raw)
    for n in [1, 127, 128]:
        for timeout, expected in [
            (None, 120),
            (0, 1),
            (599, 599),
            (600, 600),
            (601, 600),
        ]:
            assert (
                p.check_request(
                    {
                        "type": "exec",
                        "id": "x" * n,
                        "command": "pwd",
                        "timeout_sec": timeout,
                    }
                )["timeout_sec"]
                == expected
            )
    for field in ["content_b64", "path", "id"]:
        msg = {"type": "write_file", "id": "a", "path": "µ", "content_b64": ""}
        assert p.check_request(msg)["content"] == b""
        del msg[field]
        with pytest.raises(p.ProtocolError):
            p.check_request(msg)
    for bad in ["%%%", None, 0, encode(b"x" * 10000001)]:
        with pytest.raises(p.ProtocolError):
            p.check_request(
                {"type": "write_file", "id": "a", "path": "x", "content_b64": bad}
            )
    for n in (9999999, 10000000):
        assert (
            len(
                p.check_request(
                    {
                        "type": "write_file",
                        "id": "a",
                        "path": "x",
                        "content_b64": encode(b"x" * n),
                    }
                )["content"]
            )
            == n
        )
    with pytest.raises(p.ProtocolError):
        p.check_request(
            {"type": "http", "id": "1", "url": "http://localhost/", "method": "TRACE"}
        )
    assert not p.mcp_allows("https://example.invalid", [])
