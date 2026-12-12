from lab import evaluation as ev


def test_denial(monkeypatch):
    monkeypatch.delenv("PITTS_FREE_LOCAL", raising=False)
    assert not ev.local({"mode": "self-hosted"})
    monkeypatch.setattr(ev, "catalog", lambda: {"tasks": {"a": "civil"}})
    args, blocked = ev.plan(ev.Plan(tasks=["a"]))
    assert blocked and "--no-export" in args and args[args.index("--trials") + 1] == "1"


def test_access(monkeypatch):
    monkeypatch.setattr(ev, "token", "")

    def offline(*args, **kwargs):
        raise ev.httpx.ConnectError("sensitive")

    monkeypatch.setattr(ev.httpx, "get", offline)
    assert "sensitive" not in ev.verify("sensitive")
    assert not ev.verified


def test_artifact_safety(tmp_path):
    from lab.submission import inventory

    (tmp_path / "link").symlink_to(tmp_path)
    assert "Link" in inventory(tmp_path)
