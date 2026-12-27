"""Offline exercises for the single-process Community Cloud entry point."""
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from processing import tesseract_command
from test_demo import ROOT, needs


@needs("streamlit", "sklearn", "httpx")
class Hosted(unittest.TestCase):
    def setUp(self):
        from streamlit.testing.v1 import AppTest
        self.app = lambda: AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=30).run()
        self.enterContext(patch.dict(os.environ, LLM_MODEL="unused", LLM_API_KEY="unused"))
        # Windows asyncio uses a socketpair internally. Guard client calls instead.
        self.network = self.enterContext(patch("socket.create_connection", side_effect=AssertionError("Network")))
        self.http = self.enterContext(patch("httpx.Client.request", side_effect=AssertionError("HTTP")))
        self.database = self.enterContext(patch("sqlite3.connect", side_effect=AssertionError("Database")))

    def tearDown(self):
        self.network.assert_not_called()
        self.http.assert_not_called()
        self.database.assert_not_called()

    def click(self, app, label):
        next(b for b in app.button if b.label == label).click().run()
        self.assertFalse(app.exception)

    def test_isolation_review_reset(self):
        first = self.app()
        self.assertFalse(first.exception)
        self.assertFalse(first.file_uploader)
        self.assertIn("not private", first.warning[0].value)
        self.assertEqual(first.text_area[0].proto.max_chars, 600)
        first.text_area[0].input("Dry taps and no water supply.").run()
        self.click(first, "Classify")
        self.assertEqual(first.metric[0].label, "Water")
        first.selectbox(key="choice").select("Other").run()
        self.click(first, "Record decision")
        self.assertIn("Other", first.success[0].value)
        second = self.app()
        self.assertFalse(second.metric)
        self.assertFalse(second.text_area[0].value)
        second.text_area[0].input("Power cuts and low voltage.").run()
        self.click(second, "Classify")
        self.assertEqual(second.metric[0].label, "Electricity")
        first.run()
        self.assertIn("Other", first.success[0].value)
        first.text_area[0].input("Another fictional complaint").run()
        self.assertFalse(first.success)
        self.assertFalse(first.metric)
        self.click(second, "Clear session")
        self.assertFalse(second.text_area[0].value)
        self.assertFalse(second.metric)
        self.assertNotIn("result", second.session_state)

    def test_validation_and_ocr_failure(self):
        app = self.app()
        app.text_area[0].input("123").run()
        self.click(app, "Classify")
        self.assertTrue(app.error)
        with patch("processing.extract", side_effect=ValueError("Unavailable")):
            self.click(app, "Run OCR and replace draft")
            self.assertIn("OCR unavailable", app.error[0].value)
        app.text_area[0].input("xyzxyz").run()
        self.click(app, "Classify")
        self.assertEqual(app.metric[0].label, "Unclassified")

    @needs("cv2", "pytesseract", "PIL")
    def test_cleanup_on_engine_error(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder, patch.object(tempfile, "tempdir", folder):
            app = self.app()
            with patch("pytesseract.pytesseract.run_tesseract", side_effect=RuntimeError("timeout")):
                self.click(app, "Run OCR and replace draft")
            self.assertTrue(app.error)
            self.assertEqual(list(Path(folder).iterdir()), [])

    @needs("cv2", "pytesseract", "PIL")
    @unittest.skipUnless(shutil.which(tesseract_command()), "Missing Tesseract")
    def test_samples_and_cleanup(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder, patch.object(tempfile, "tempdir", folder):
            app = self.app()
            for location, expected in zip(app.selectbox[0].options, ["Water", "Roads", "Sanitation", "Electricity"]):
                app.selectbox[0].select(location).run()
                self.assertFalse(app.metric)
                self.click(app, "Run OCR and replace draft")
                self.assertFalse(app.error)
                self.assertIn("FICTIONAL", app.text_area[0].value)
                self.click(app, "Classify")
                self.assertEqual(app.metric[0].label, expected)
                self.assertEqual(list(Path(folder).iterdir()), [])
