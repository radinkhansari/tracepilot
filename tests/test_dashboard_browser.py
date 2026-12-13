"""Optional dashboard smoke test against a local Uvicorn server."""
import importlib.util
import json
from os import getenv
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
import unittest
from unittest.mock import patch


@unittest.skipUnless(
    getenv("TRACEPILOT_BROWSER_TEST") == "1" and importlib.util.find_spec("playwright"),
    "Install Playwright and set TRACEPILOT_BROWSER_TEST=1",
)
class DashboardBrowserTests(unittest.TestCase):
    def test_submit_and_reload_report_in_chromium(self):
        from playwright.sync_api import expect, sync_playwright
        from uvicorn import Config, Server

        fixture = Path(__file__).parents[1] / "examples" / "incident.json"
        payload = json.loads(fixture.read_bytes())
        payload["evidence"][0]["content"] += ' <b id="untrusted-marker">literal markup</b>'

        with TemporaryDirectory() as directory, patch.dict("os.environ", {
            "TRACEPILOT_DB": str(Path(directory) / "test.db"),
            "TRACEPILOT_EMBEDDING_MODEL_DIR": "",
            "TRACEPILOT_RERANKER_MODEL_DIR": "",
            "TRACEPILOT_OLLAMA_MODEL": "",
            "TRACEPILOT_LANGGRAPH": "",
        }), socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
            server = Server(Config("tracepilot.api:app", log_level="error"))
            runner = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
            runner.start()
            try:
                deadline = monotonic() + 5
                while not server.started and runner.is_alive() and monotonic() < deadline:
                    sleep(.02)
                self.assertTrue(server.started, "Local Uvicorn did not start")

                with sync_playwright() as browser_tools:
                    browser = browser_tools.chromium.launch(executable_path=getenv("TRACEPILOT_CHROMIUM_PATH"))
                    try:
                        page = browser.new_page()
                        page.goto(origin)
                        page.get_by_label("Incident JSON").fill(json.dumps(payload))
                        page.get_by_role("button", name="Investigate").click()
                        expect(page.get_by_role("heading", name="Ranked evidence")).to_be_visible()
                        expect(page.get_by_text('literal markup</b>', exact=False).first).to_be_visible()
                        expect(page.locator("#untrusted-marker")).to_have_count(0)

                        saved_id = page.get_by_label("Saved report ID").input_value()
                        self.assertTrue(saved_id)
                        page.reload()
                        page.get_by_label("Saved report ID").fill(saved_id)
                        page.get_by_role("button", name="Retrieve report").click()
                        expect(page.get_by_role("heading", name="Review required")).to_be_visible()
                        expect(page.get_by_label("Saved report ID")).to_have_value(saved_id)

                        page.get_by_label("Saved report ID").fill("missing")
                        page.get_by_role("button", name="Retrieve report").click()
                        expect(page.get_by_text("Report not found")).to_be_visible()
                    finally:
                        browser.close()
            finally:
                server.should_exit = True
                runner.join(timeout=5)
            self.assertFalse(runner.is_alive(), "Local Uvicorn did not shut down")
