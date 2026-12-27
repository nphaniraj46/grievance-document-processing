"""Actual dashboard widgets, loopback API, local OCR and isolated SQLite."""
import os
import shutil
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from test_demo import ROOT, needs
from processing import tesseract_command


@needs("uvicorn", "streamlit", "httpx", "fastapi", "sklearn", "cv2", "pytesseract", "PIL")
@unittest.skipUnless(shutil.which(tesseract_command()), "Missing Tesseract")
class LocalFlow(unittest.TestCase):
    def test_four_pages(self):
        import httpx
        import uvicorn
        from streamlit.testing.v1 import AppTest
        from api import create_app
        from storage import Store

        with tempfile.TemporaryDirectory(dir=ROOT) as folder, socket.socket() as sock:
            path = Path(folder) / "cases.sqlite3"
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            server = uvicorn.Server(uvicorn.Config(create_app(path), host="127.0.0.1",
                                                   port=port, log_level="error", access_log=False, ws="none"))
            worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            with patch.dict(os.environ, GRIEVANCE_API_PORT=str(port), LLM_API_KEY="", LLM_MODEL="",
                            TEMP=folder, TMP=folder):
                worker.start()
                try:
                    deadline = time.monotonic() + 20
                    while not server.started and worker.is_alive() and time.monotonic() < deadline:
                        time.sleep(0.05)
                    self.assertTrue(server.started)
                    with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as client:
                        self.exercise(client, AppTest)
                finally:
                    server.should_exit = True
                    worker.join(timeout=15)
                    self.assertFalse(worker.is_alive())
            rows = Store(path).all()
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows[0]["prediction"], "Water")
            self.assertEqual(rows[0]["decision"], "Other")
            print(f"Loopback API stopped on {port}. Four cases verified after reopening SQLite.")

    def exercise(self, client, AppTest):
        self.assertFalse(client.get("/cases").json()["configured"])
        self.assertEqual(client.post("/ocr", json={"data": "YWJj"}).status_code, 422)
        app = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=45).run()

        def click(label):
            next(b for b in app.button if b.label == label).click().run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)

        source = (ROOT / "samples.ps1").read_text(encoding="utf-8")
        for number, name in enumerate(["electricity", "roads", "sanitation", "water"], 1):
            page = ROOT / "samples" / (name + ".png")
            app.file_uploader[0].set_value((page.name, page.read_bytes(), "image/png")).run()
            click("Extract text and replace draft")
            text = app.text_area(key="draft").value
            line = next(s for s in source.splitlines() if s.strip().startswith(name + " ="))
            expected = "FICTIONAL COMPLAINT " + " ".join(line.split('"')[1::2])
            self.assertEqual(" ".join(text.split()), expected)
            if name == "water":
                text += "\nThe issue continues today."
                app.text_area(key="draft").input(text).run()
            click("Classify and save")
            row = client.get("/cases").json()["items"][0]
            self.assertEqual(row["id"], number)
            self.assertEqual(row["body"], text)
            self.assertEqual(row["source"], "OCR")
            self.assertEqual(row["prediction"], name.title())
            self.assertEqual(row["method"], "Local")
            self.assertTrue(row["summary"])
            self.assertIsNone(row["decision"])
            self.assertEqual(app.text_area(key="draft").value, "")
            print(f"{name}: {row['prediction']} {row['confidence']:.2%}, {row['summary']}")
        self.assertEqual(app.metric[0].value, "4")
        self.assertEqual(len(app.get("progress")), 5)
        next(s for s in app.selectbox if s.label == "Confirm or override").select("Other")
        next(t for t in app.text_area if t.label == "Reviewer notes").input("Demo override")
        click("Save decision")
        self.assertEqual(app.metric[3].value, "1")
        next(s for s in app.selectbox if s.label == "Status").select("Reviewed").run()
        self.assertTrue(any("1 matching" in s.label for s in app.selectbox))
        self.assertEqual(client.get("/cases").json()["items"][0]["notes"], "Demo override")
