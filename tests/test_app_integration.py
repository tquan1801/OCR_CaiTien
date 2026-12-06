"""Headless Streamlit checks. OCR and HTTP are never called live in this suite."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np
from streamlit.testing.v1 import AppTest

from metadata_extractor import extract_metadata


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = json.loads((Path(__file__).parent / "fixtures" / "user_screenshots.json").read_text(encoding="utf-8"))


def app_with_fixture(name):
    fixture = copy.deepcopy(FIXTURES[name])
    metadata = extract_metadata(fixture["results"], image_size=fixture["image_size"])
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15)
    app.session_state["book_analysis"] = {
        "version": "2.5.2", "run_id": 1, "image_id": name,
        "image_size": fixture["image_size"], "results": fixture["results"],
        "metadata": metadata, "timings": {"seconds": .01, "ocr_calls": 1},
        "config": {}, "warnings": [], "preview": np.zeros((20, 20, 3), dtype=np.uint8),
    }
    return app


def search_button(app):
    return next(button for button in app.button if button.label == "🔍 Tìm thông tin sách")


class AppIntegrationTests(unittest.TestCase):
    def assert_app_ok(self, app):
        self.assertFalse(app.exception, [exception.message for exception in app.exception])

    def test_simplified_controls_and_raw_fragments_render(self):
        app = app_with_fixture("short_stacked_title").run()
        self.assert_app_ok(app)
        self.assertEqual(app.text_input(key="title_1").value, "rp ròn cánh hc")
        self.assertEqual(app.text_input(key="author_1").value, "")
        labels = [widget.label.casefold() for kind in
                  (app.text_input, app.slider, app.select_slider, app.checkbox, app.button)
                  for widget in kind]
        for label in labels:
            self.assertNotIn("corpus", label)
            self.assertNotIn("truy vấn", label)
            self.assertNotIn("số từ khóa", label)
        options = {item.label: item.value for item in app.checkbox}
        self.assertFalse(options["OCR bổ sung khi thiếu thông tin (tối đa 3 lượt)"])
        self.assertFalse(options["Dùng NER nhận diện tác giả (chậm hơn)"])
        self.assertTrue(any("Kawabata Yasunari" in item.value for item in app.caption))
        self.assertEqual(len(app.get("download_button")), 1)
        self.assertFalse(search_button(app).disabled)

    def test_one_click_sends_one_http_request_and_rerun_does_not_repeat(self):
        response = Mock()
        response.json.return_value = {"organic": [{
            "title": "Tên sách người dùng kiểm tra", "link": "https://example.test/book",
            "snippet": "Thông tin của một tác phẩm để kiểm thử giao diện.",
        }]}
        with tempfile.TemporaryDirectory() as cache, \
             patch("serper_search.CACHE_DIR", Path(cache)), \
             patch.dict("os.environ", {"SERPER_API_KEY": "test-placeholder"}), \
             patch("serper_search.requests.post", return_value=response) as request, \
             patch("ocr_recovery.recognize_cover") as recognize:
            app = app_with_fixture("oversized_heading").run()
            self.assert_app_ok(app)
            request.assert_not_called()
            search_button(app).click().run()
            self.assert_app_ok(app)
            self.assertEqual(request.call_count, 1)
            self.assertIn("tieng th dai qua", request.call_args.kwargs["json"]["q"])
            app.run()
            self.assert_app_ok(app)
            self.assertEqual(request.call_count, 1)
            app.text_input(key="title_1").set_value("Tên đã sửa để kiểm tra").run()
            self.assert_app_ok(app)
            self.assertEqual(request.call_count, 1)
            self.assertNotIn("book_search", app.session_state)
            recognize.assert_not_called()

    def test_collection_abstains_and_manual_title_enables_search(self):
        with patch("serper_search.search_book", return_value=([], [])) as search:
            app = app_with_fixture("collection_only").run()
            self.assert_app_ok(app)
            self.assertTrue(search_button(app).disabled)
            search.assert_not_called()
            app.text_input(key="title_1").set_value("Tên sách do người dùng nhập").run()
            self.assert_app_ok(app)
            self.assertFalse(search_button(app).disabled)
            search.assert_not_called()
            search_button(app).click().run()
            self.assert_app_ok(app)
            self.assertEqual(search.call_count, 1)
            metadata = search.call_args.args[0]
            self.assertEqual(metadata["title_fragments"], ["Tên sách do người dùng nhập"])
            self.assertEqual(metadata["status"], "candidate")
            self.assertTrue(metadata["can_search"])

    def test_valid_manual_isbn_enables_search_after_insufficient_title(self):
        response = Mock()
        response.json.return_value = {"organic": []}
        with tempfile.TemporaryDirectory() as cache, \
             patch("serper_search.CACHE_DIR", Path(cache)), \
             patch.dict("os.environ", {"SERPER_API_KEY": "test-placeholder"}), \
             patch("serper_search.requests.post", return_value=response) as request:
            app = app_with_fixture("collection_only").run()
            self.assertTrue(search_button(app).disabled)
            app.text_input(key="isbn_1").set_value("978-0-306-40615-7").run()
            self.assert_app_ok(app)
            self.assertFalse(search_button(app).disabled)
            search_button(app).click().run()
            self.assert_app_ok(app)
            self.assertEqual(request.call_count, 1)
            self.assertEqual(request.call_args.kwargs["json"]["q"], '"9780306406157" sach')


if __name__ == "__main__":
    unittest.main()
