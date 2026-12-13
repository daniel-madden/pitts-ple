import math

import pytest

from pitts.workstation import OPS, Body, Calculation, Project, analyze, properties


def scene():
    return Project(
        version="1",
        id="p",
        name="Bench",
        revision=0,
        unit="m",
        layers=[{"id": "a", "name": "Base", "color": "#008080"}],
        bodies=[
            Body(
                id="b",
                name="Rail",
                kind="Beam",
                layer="a",
                x=0,
                y=0,
                z=0,
                width=4,
                height=0.2,
                depth=0.1,
                yaw=0,
                simple_span=True,
                load=1000,
                modulus_gpa=200,
                limit_mm=0.1,
                density=1000,
            )
        ],
    )


def test_scene():
    p = scene()
    r = analyze(p)["results"]["b"]
    assert r["mass_kg"] == pytest.approx(80) and r["peak_moment_Nm"] == 1000
    assert r["deflection_mm"] == pytest.approx(0.1)
    assert (
        properties(p.bodies[0].model_copy(update={"simple_span": False}))[
            "deflection_mm"
        ]
        is None
    )
    p.bodies[0].width = 8
    assert analyze(p)["results"]["b"]["within_limit"] is False
    p.bodies.append(p.bodies[0].model_copy(update={"id": "c", "x": 9}))
    pair = analyze(p)["pairs"][0]
    assert pair["envelope_gap_m"] == 1 and not pair["possible_overlap"]
    p.bodies[1].yaw = 90
    assert analyze(p)["pairs"][0]["envelope_gap_m"] == pytest.approx(4.95)
    p.bodies[1].x = 0
    assert analyze(p)["pairs"][0]["possible_overlap"]
    for bad in (
        {"layer": "orphan"},
        {"width": 0},
        {"width": math.inf},
        {"kind": "Pipe"},
        {"x": True},
    ):
        row = p.model_dump()
        row["bodies"][0].update(bad)
        with pytest.raises(ValueError):
            Project(**row)
    with pytest.raises(ValueError):
        Project(**(p.model_dump() | {"layers": p.layers * 2}))


def test_pipe():
    b = Body(
        id="a",
        name="Pipe",
        kind="Pipe",
        layer="a",
        width=2,
        height=3,
        depth=2,
        bore=1,
        x=0,
        y=0,
        z=0,
        yaw=23,
    )
    r = properties(b)
    assert r["volume_m3"] == pytest.approx(2.25 * math.pi)
    assert r["surface_m2"] == pytest.approx(10.5 * math.pi)
    assert r["mass_kg"] is None
    with pytest.raises(ValueError):
        Body(**(b.model_dump() | {"bore": 2}))


def test_formulas():
    expected = {
        "Force": 6,
        "Axial stress": 2 / 3,
        "Elastic strain": 2 / 3,
        "Moment": 6,
        "Capacity margin": -1,
        "Hydrostatic pressure": 24,
        "Volume flow": 6,
        "Mass flow": 6,
        "Pipe friction": 135,
        "DC current": 2 / 3,
        "DC power": 6,
        "Voltage drop": 6,
        "Series": 5,
        "Parallel": 1.2,
        "Sensible heat": 24,
        "Conduction": 4.8,
        "Expansion": 24,
        "Estimate": 6,
    }
    assert OPS.keys() == expected.keys()
    for name, total in expected.items():
        inputs = dict(zip(OPS[name][0].split("|"), range(2, 8)))
        assert Calculation(operation=name, inputs=inputs).solve()[
            "value"
        ] == pytest.approx(total)
        with pytest.raises(ValueError):
            Calculation(operation=name, inputs={"length mm": 1}).solve()


def test_distribution(tmp_path):
    """Run a copied project distribution without any Lab or harness modules beyond the allowlist."""
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    for file in [
        "pitts/workstation.py",
        "lab/studio.py",
        "lab/launch.py",
        "lab/local_models.py",
        "lab/local_http.py",
        "lab/storage.py",
    ]:
        dest = tmp_path / file
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(root / file, dest)
    shutil.copytree(root / "lab/studio", tmp_path / "lab/studio")
    (tmp_path / "sample.json").write_text(scene().model_dump_json())
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            """
import sys, json, socket
sys.path.insert(0,'.')
def forbidden(*args):raise AssertionError("network")
socket.socket.connect=forbidden
socket.getaddrinfo=forbidden
from fastapi.testclient import TestClient
from lab.launch import create
client=TestClient(create(),base_url="http://localhost",headers={'X-Pitts':'1'})
assert client.get('/').status_code==200
catalog=client.get('/studio/catalog').json()
assert not catalog['extensions'] and 'Force' in catalog['operations']
assert client.get('/studio/assets/three.js').status_code==200
p=json.load(open('sample.json'))
def post(path,body):return client.post('/studio/'+path,json=body)
assert post('save',p).json()['revision']==1
assert post('save',p).status_code==409
old=client.get('/studio/open/p/1').json()
old['bodies'][0]['width']=10
assert post('save',old).json()['revision']==2
assert client.get('/studio/open/p/1').json()['bodies'][0]['width']==4
assert len(client.get('/studio/history').json())==2
assert client.get('/studio/open/p/3').status_code==404
report=post('analyze',old).json()
assert report['results']['b']['within_limit'] is False
assert post('calculate',{'operation':'Force','inputs':{'mass kg':4,'acceleration m/s²':3}}).json()['value']==12
assert post('calculate',{'operation':'Force','inputs':{}}).status_code==422
assert post('models',{'protocol':'openai','port':8090}).status_code==403
assert post('save',dict(old,bodies=[{}])).status_code==422
assert client.get('/api/status').status_code==404
assert 'lab.app' not in sys.modules
""",
        ],
        cwd=tmp_path,
        env={"PITTS_HOME": str(tmp_path)},
        check=True,
        timeout=15,
    )


@pytest.mark.parametrize("protocol", ["openai", "ollama"])
def test_local_adapter(protocol, tmp_path, monkeypatch):
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from fastapi.testclient import TestClient

    from lab import storage
    from lab.studio import standalone

    monkeypatch.setattr(storage, "HOME", tmp_path)
    native = protocol == "ollama"
    calls = []

    class Gateway(BaseHTTPRequestHandler):
        def reply(self, data):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())

        def do_GET(self):
            assert self.path == ("/api/tags" if native else "/v1/models")
            self.reply({"models": [{"name": "test"}], "data": [{"id": "test"}]})

        def do_POST(self):
            assert self.path == ("/api/chat" if native else "/v1/chat/completions")
            data = json.loads(self.rfile.read(int(self.headers["content-length"])))
            calls.append(data)
            msg = {"content": "42"}
            args = {"value": 42}
            if "create_box" in data["messages"][0]["content"]:
                msg = {
                    "content": json.dumps(
                        {
                            "operation": "create_box",
                            "unit": "mm",
                            "width": 3000,
                            "height": 200,
                            "depth": 2000,
                        }
                    )
                }
            elif "tools" in data:
                msg = {
                    "tool_calls": [
                        {
                            "function": {
                                "name": "record",
                                "arguments": args if native else json.dumps(args),
                            }
                        }
                    ]
                }
            elif "format" in data or "response_format" in data:
                msg = {"content": json.dumps(args)}
            self.reply({"message": msg} if native else {"choices": [{"message": msg}]})

    with HTTPServer(("127.0.0.1", 0), Gateway) as gateway:
        thread = threading.Thread(target=gateway.serve_forever, daemon=True)
        thread.start()
        try:
            client = TestClient(
                standalone(), base_url="http://localhost", headers={"X-Pitts": "1"}
            )
            payload = {"port": gateway.server_port, "protocol": protocol}
            monkeypatch.setenv(
                "PITTS_OFFLINE_SERVER", f"{protocol}:{gateway.server_port}"
            )
            monkeypatch.setenv("PITTS_OFFLINE_MODEL", "test")

            def request(**kw):
                return client.post("/studio/models", json=payload | kw)

            assert request().json() == {"models": ["test"]}
            assert request(model="unknown", mode="text").status_code == 403
            assert request(port=80).status_code == 422
            for mode in ["tool", "text", "json"]:
                assert request(model="test", mode=mode).json()["matched"]
            proposal = request(
                model="test", mode="propose", objective="Box 3 by .2 by 2 m"
            ).json()["change"]
            original = scene()

            def preview():
                return client.post(
                    "/studio/preview",
                    json={
                        "project": original.model_dump(),
                        "layer": "a",
                        "change": proposal,
                        "identifier": "new",
                    },
                )

            assert preview().json()["results"]["new"]["volume_m3"] == pytest.approx(1.2)
            assert client.get("/studio/history").json() == []
            original.layers[0].locked = True
            assert preview().status_code == 422
            assert len(calls) == 4 and all(
                c["model"] == "test" and c["stream"] is False for c in calls
            )
        finally:
            gateway.shutdown()
            thread.join()


def test_examples():
    from pathlib import Path

    from pitts.workstation import MATERIALS

    examples = Path(__file__).resolve().parents[1] / "lab/studio/examples"
    projects = {
        p.stem: Project.model_validate_json(p.read_bytes())
        for p in examples.glob("*.json")
    }
    assert set(projects) == {"shed", "layout", "facility", "riser", "platform"}
    for project in projects.values():
        stats = analyze(project)
        assert len(stats["pairs"]) == math.comb(len(project.bodies), 2)
        assert all(v["volume_m3"] > 0 for v in stats["results"].values())
    p = projects["platform"]
    assert properties(p.bodies[1])["mass_kg"] == 200
    p.layers[0].visible = False
    assert properties(p.bodies[0])["volume_m3"] == pytest.approx(0.6)
    for material, density in MATERIALS.items():
        data = p.bodies[0].model_dump() | {
            "reference": "elements/1",
            "density": density,
            "material": material,
        }
        assert properties(Body(**data))["mass_kg"] == pytest.approx(0.6 * density)
        with pytest.raises(ValueError):
            Body(**(data | {"density": 1}))
