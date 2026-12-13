"""Chromium walks a real uvicorn instance with an isolated data store."""

import json
import shutil
import socket
import threading

import uvicorn
from playwright.sync_api import expect, sync_playwright

from lab import evaluation as ev
from lab import storage
from lab.app import app


def test_journey(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "HOME", tmp_path)
    storage.init()
    monkeypatch.setattr(ev, "token", "")
    monkeypatch.setattr(ev, "verified", False)
    monkeypatch.setattr(ev.httpx, "get", lambda *args, **kwargs: ev.httpx.Response(401))
    with socket.socket() as sock, sync_playwright() as pw:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", ws="none"))
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            browser = pw.chromium.launch(
                executable_path=shutil.which("chromium") or None
            )
            page = browser.new_page()
            page.set_default_timeout(7500)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(
                "http://127.0.0.1:" + str(sock.getsockname()[1]) + "/static/index.html"
            )

            def button(name):
                return page.get_by_role("button", name=name, exact=True)

            def click(name):
                button(name).click()

            expect(page.locator("#summary")).to_contain_text("Ready", timeout=15000)
            for name in (
                "Overview",
                "Setup",
                "Tasks and Runs",
                "Results",
                "Research",
                "Submission",
                "Test Lab",
            ):
                click(name)
                expect(page.get_by_role("heading", level=1)).to_have_text(name)
            expect(button("Run selection")).to_be_enabled(timeout=30000)
            click("Setup")
            page.locator("#hf").fill("test-only-canary")
            click("Verify access")
            expect(page.locator("output")).to_contain_text("unverified")
            expect(page.locator("#hf")).to_have_value("")
            page.get_by_role("combobox", name="Profile", exact=True).select_option(
                "personal"
            )
            page.get_by_label("Agent identifier").fill("offline")
            page.get_by_label("Judge identifier").fill("script")
            click("Save settings")
            expect(page.locator("output")).to_have_text("Settings saved")
            expect(button("Probe local tools")).to_be_disabled()
            click("Tasks and Runs")
            page.get_by_role("combobox", name="Harness", exact=True).select_option(
                "minimal"
            )
            page.get_by_label("Parallel tasks").fill("2")
            page.get_by_label("Timeout · minutes").fill("10")
            page.get_by_label("Kit cancellation test").check()
            page.get_by_label("Export to separate run entry").check()
            click("Run preflight")
            expect(page.locator("#preview")).to_contain_text(
                "authorized", timeout=15000
            )
            expect(button("Execute reviewed command")).to_be_disabled()
            click("Run demonstration")
            expect(button("Cancel active job")).to_be_enabled()
            page.reload()
            click("Tasks and Runs")
            click("Cancel active job")
            expect(page.locator("#live")).to_contain_text("cancelled")
            page.get_by_label("Repair limit").fill("1")
            click("Run demonstration")
            expect(page.locator("#live")).to_contain_text("complete", timeout=10000)
            click("Results")
            page.locator("#history summary").first.click()
            expect(page.locator("#history")).to_contain_text("2400")
            click("Research")
            page.get_by_role("combobox", name="Type", exact=True).select_option(
                "Decision"
            )
            page.get_by_label("Research note").fill("independent observation")
            click("Record note")
            expect(page.locator("#notebook")).to_contain_text("independent observation")
            with page.expect_download() as doc:
                page.get_by_text("Markdown", exact=True).click()
            assert "independent observation" in doc.value.path().read_text()
            click("Submission")
            expect(page.locator("#checks")).to_contain_text("Not established")
            click("Test Lab")
            page.locator("#vvSuite").select_option("scenario")
            page.locator("#behavior").select_option("units")
            page.get_by_label("Seed", exact=True).fill("88")
            click("Run selection")
            expect(page.locator("#vvRows")).to_contain_text("failed", timeout=30000)
            page.locator("#vvRows summary").first.click()
            page.locator("#vvRows details details summary").first.click()
            expect(page.locator("#vvRows")).to_contain_text("Unmet checks: unit")
            with page.expect_download() as download:
                page.get_by_text("JSON report", exact=True).click()
            report = json.loads(download.value.path().read_text())
            assert report["config"]["seed"] == 88
            assert "test-only-canary" not in str(report)
            click("Replay failures")
            expect(page.locator("#vvRows > details")).to_have_count(2, timeout=30000)
            page.locator("#vvSuite").select_option("quick")
            click("Run selection")
            click("Cancel test run")
            expect(page.locator("#vvRows")).to_contain_text("cancelled", timeout=15000)
            page.set_viewport_size({"width": 390, "height": 844})
            page.keyboard.press("Tab")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.screenshot(path="browser.png", full_page=True)
            assert not errors
            browser.close()
        finally:
            server.should_exit = True
            thread.join(5)


def test_workbench(tmp_path, monkeypatch):
    from lab.studio import standalone

    monkeypatch.setattr(storage, "HOME", tmp_path)
    with socket.socket() as sock, sync_playwright() as pw:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(
            uvicorn.Config(standalone(), log_level="error", ws="none")
        )
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            browser = pw.chromium.launch(
                executable_path=shutil.which("chromium") or None,
                args=["--enable-unsafe-swiftshader"],
            )
            page = browser.new_page()
            page.set_default_timeout(7000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on(
                "console", lambda m: print(m.text[:200]) if m.type == "error" else None
            )
            page.goto("http://127.0.0.1:" + str(sock.getsockname()[1]))

            def node(name):
                return page.locator("#" + name)

            def click(name):
                node(name).click()

            expect(node("analysis")).to_contain_text("within limit · true")
            assert node("workspace").locator("option").count() == 1
            canvas = page.locator("canvas")
            expect(canvas).to_be_visible()
            first = canvas.screenshot()
            page.get_by_role("button", name="Left seat").click()
            assert first != canvas.screenshot()
            page.get_by_role("button", name="Beam", exact=True).click()
            expect(node("check")).to_have_text("Deflection within limit")
            node("view").select_option("Top")
            assert first != canvas.screenshot()
            page.get_by_label("Width m", exact=True).fill("9")
            page.keyboard.press("Tab")
            expect(node("analysis")).to_contain_text("within limit · false")
            click("undo")
            expect(node("analysis")).to_contain_text("within limit · true")
            click("redo")
            node("unit").select_option("mm")
            expect(page.get_by_label("Width mm", exact=True)).to_have_value("9000")
            click("save")
            expect(node("status")).to_contain_text("Revision 1")
            page.reload()
            expect(node("status")).to_contain_text("Revision 1")
            click("fresh")
            click("load")
            expect(node("analysis")).to_contain_text("within limit · false")
            framed = canvas.screenshot()
            click("fit")
            assert framed == canvas.screenshot()
            node("kind").select_option("Pipe")
            click("add")
            expect(node("analysis")).to_contain_text("volume")
            for key in ["wire", "clip", "grid", "focus", "fit", "isolate"]:
                click(key)
            for i in range(4):
                node("output").select_option(index=i)
                with page.expect_download() as event:
                    click("export")
                data = event.value.path().read_bytes()
                if i == 0:
                    assert json.loads(data)["bodies"][-1]["kind"] == "Pipe"
                if i == 1:
                    assert len(json.loads(data)["results"]) == 6
                if i == 2:
                    assert b"volume_m3" in data
                if i == 3:
                    assert (
                        len(data)
                        == 84 + 50 * int.from_bytes(data[80:84], "little")
                        > 84
                    )
            click("math")
            node("search").fill("nonexistent")
            expect(node("solve")).to_be_disabled()
            node("search").fill("acceleration")
            expect(node("op")).to_have_value("Force")
            page.get_by_label("mass kg", exact=True).fill("2")
            page.get_by_label("acceleration m/s²").fill("5")
            click("solve")
            expect(node("answer")).to_have_text("10 N")
            page.keyboard.press("Escape")
            click("model")
            click("discover")
            expect(node("message")).to_contain_text("No approved")
            page.keyboard.press("Escape")
            assert not errors
            browser.close()
        finally:
            server.should_exit = True
            thread.join(5)
