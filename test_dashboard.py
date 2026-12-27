from unittest.mock import patch
import unittest
from test_demo import ROOT, needs


@needs("streamlit", "httpx", "pandas")
class Dashboard(unittest.TestCase):
    def test_manual_intake_and_review(self):
        import httpx
        from streamlit.testing.v1 import AppTest

        items = []
        labels = ["Electricity", "Roads", "Sanitation", "Water"]

        def respond(method, url, **kwargs):
            if method == "GET":
                return httpx.Response(200, json=dict(items=items, labels=labels, configured=False))
            payload = kwargs["json"]
            if url == "/cases":
                items.append(dict(id=1, body=payload["text"], source=payload["source"],
                                  prediction="Water", confidence=0.52, summary="Dry taps",
                                  created="2026-01-01 08:00:00", reviewed=None,
                                  method="Local", decision=None, notes=""))
            elif url == "/cases/1/review":
                items[0].update(payload)
            else:
                raise AssertionError(url)
            return httpx.Response(200, json=items[0])

        with patch("httpx.Client.request", side_effect=respond):
            app = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=20).run()
            self.assertFalse(app.exception)
            app.text_area(key="draft").input("Dry taps").run()
            next(b for b in app.button if b.label == "Classify and save").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(items[0]["body"], "Dry taps")
            next(s for s in app.selectbox if s.label == "Confirm or override").select("Other")
            next(b for b in app.button if b.label == "Save decision").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(items[0]["decision"], "Other")
            self.assertEqual(app.metric[3].value, "1")
            self.assertEqual(len(app.get("progress")), 2)
