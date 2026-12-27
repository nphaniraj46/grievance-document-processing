import base64
import csv
import importlib.util
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from processing import clean, local_summary, preprocess, extract, tesseract_command
from remote import summarize

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "samples/water.png"


def needs(*names):
    missing = [name for name in names if importlib.util.find_spec(name) is None]
    return unittest.skipIf(bool(missing), "Missing " + ", ".join(missing))


class Core(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(clean("  Ｗater\n @  leak! "), "Water leak!")

    def test_summary(self):
        body = "FICTIONAL COMPLAINT\nOur taps are dry. Restore the water supply. A third sentence follows."
        self.assertEqual(local_summary(body), "Our taps are dry. Restore the water supply.")
        self.assertLessEqual(len(local_summary("long " * 150)), 280)

    def test_dataset(self):
        from collections import Counter
        with (ROOT / "data/grievances.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(set(clean(r["text"]) for r in rows)), 48)
        self.assertEqual(Counter(r["label"] for r in rows),
                         dict(Water=12, Roads=12, Electricity=12, Sanitation=12))

    def test_schema(self):
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)
        con.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
        insert = "INSERT INTO cases(source,body,prediction,confidence,summary) VALUES(?,?,?,?,?)"
        con.execute(insert, ("Manual", "It's dark", "Roads", 0.3, "Dark"))
        con.execute("UPDATE cases SET decision='Electricity' WHERE id=1")
        self.assertEqual(con.execute("SELECT prediction,decision,method FROM cases").fetchone(),
                         ("Roads", "Electricity", "Local"))
        with self.assertRaises(sqlite3.IntegrityError):
            con.execute(insert, ("OCR", "x", "Roads", 2, "x"))

    def test_local_default(self):
        with patch.dict(os.environ, {"LLM_API_KEY": "mock", "LLM_MODEL": "mock"}), patch.dict("sys.modules", {"httpx": None}):
            self.assertEqual(summarize("text", "local"), ("local", "Local"))
        with patch.dict(os.environ, {"LLM_API_KEY": ""}):
            self.assertEqual(summarize("text", "local", consent=True), ("local", "Local"))

    @needs("httpx")
    def test_opt_in(self):
        import httpx
        with patch.dict(os.environ, {"LLM_API_KEY": "mock", "LLM_MODEL": "mock"}), patch("httpx.Client") as client:
            post = client.return_value.__enter__.return_value.post
            post.return_value.json.return_value = {"choices": [{"message": {"content": "Short"}}]}
            self.assertEqual(summarize("draft", "local", consent=True), ("Short", "LLM"))
            self.assertEqual(post.call_args.kwargs["json"]["messages"][-1]["content"], "draft")
            post.side_effect = httpx.TimeoutException("timeout")
            self.assertEqual(summarize("draft", "local", consent=True), ("local", "Local"))

    @needs("cv2", "numpy", "PIL")
    def test_preprocess(self):
        image = preprocess(SAMPLE.read_bytes())
        self.assertEqual(image.shape, (480, 1450))
        self.assertEqual(set(image.flatten()), {0, 255})
        with self.assertRaises(ValueError):
            preprocess(b"invalid")

    @needs("cv2", "numpy", "PIL", "pytesseract")
    @unittest.skipUnless(shutil.which(tesseract_command()), "Missing Tesseract")
    def test_real_ocr(self):
        self.assertIn("water", extract(SAMPLE.read_bytes()).lower())

    @needs("sklearn")
    def test_training(self):
        from train import classify, dataset, evaluate, fit
        model = fit(*dataset())
        self.assertEqual(classify(model, "water supply")[0], "Water")
        self.assertEqual(classify(model, "xyzxyz"), ("Unclassified", 0))
        report = evaluate()
        self.assertEqual(report["held_out"], 12)
        self.assertEqual(report, evaluate())

    @needs("PIL")
    def test_images(self):
        from PIL import Image
        samples = list((ROOT / "samples").glob("*.png"))
        self.assertEqual(len(samples), 4)
        for sample in samples:
            with Image.open(sample) as image:
                self.assertEqual(image.size, (1450, 480))
                self.assertEqual(image.convert("L").getextrema(), (0, 255))
                self.assertLess(image.convert("L").point(lambda p: 255-p).getbbox()[2], 1450)

    @needs("sklearn")
    def test_local_case_cycle(self):
        from storage import Store
        from train import fit, dataset
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            path = Path(folder) / "cases.sqlite3"
            store = Store(path)
            body = "The drinking water supply has stopped."
            row = store.submit(fit(*dataset()), "Manual", body)
            self.assertEqual(row["summary"], body)
            self.assertEqual(row["prediction"], "Water")
            self.assertIsNone(row["decision"])
            store.review(row["id"], "Other", "Editor's check")
            store.update_summary(row["id"], "Test summary", "LLM")
            reopened = Store(path)
            saved = reopened.get(row["id"])
            self.assertEqual(reopened.all(), [saved])
            self.assertEqual(saved["notes"], "Editor's check")
            self.assertEqual(saved["decision"], "Other")
            self.assertEqual(saved["prediction"], "Water")
            self.assertEqual(saved["summary"], "Test summary")
            with self.assertRaises(LookupError):
                reopened.get(999)

    @needs("fastapi", "pydantic", "httpx", "sklearn")
    def test_workflow(self):
        from api import create_app
        from fastapi.testclient import TestClient
        with tempfile.TemporaryDirectory(dir=ROOT) as folder, patch("api.summarize") as remote:
            path = Path(folder) / "test.sqlite"
            with TestClient(create_app(path)) as client:
                with patch("api.extract", return_value="Water supp1y"):
                    result = client.post("/ocr", json={"data": base64.b64encode(SAMPLE.read_bytes()).decode()})
                    self.assertEqual(result.json()["text"], "Water supp1y")
                self.assertEqual(client.post("/cases", json={"text": " "}).status_code, 422)
                row = client.post("/cases", json={"text": "Water supply", "source": "OCR"}).json()
                self.assertEqual(row["prediction"], "Water")
                self.assertEqual(row["summary"], "Water supply")
                self.assertIsNone(row["decision"])
                for consent in (False, "true", 1):
                    self.assertGreaterEqual(client.post("/cases/1/summary", json={"consent": consent}).status_code, 400)
                self.assertEqual(client.post("/cases/1/review", json={"decision": "Bad"}).status_code, 422)
                client.post("/cases/1/review", json={"decision": "Other", "notes": "Mixed issues"})
                remote.assert_not_called()
                remote.return_value = ("Short", "LLM")
                client.post("/cases/1/summary", json={"consent": True})
                remote.assert_called_once_with("Water supply", "Water supply", consent=True)
            with TestClient(create_app(path)) as client:
                row = client.get("/cases").json()["items"][0]
                self.assertEqual((row["decision"], row["prediction"], row["summary"]), ("Other", "Water", "Short"))
