"""Regression contracts derived from screenshots, not an end-to-end OCR benchmark."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from metadata_extractor import extract_metadata, metadata_keywords
from query_builder import build_query
from serper_search import search_book, normalize_search_query


FIXTURES = json.loads((Path(__file__).parent / "fixtures" / "user_screenshots.json").read_text(encoding="utf-8"))


def parse_fixture(name):
    fixture = FIXTURES[name]
    return extract_metadata(copy.deepcopy(fixture["results"]), image_size=tuple(fixture["image_size"]), use_ner=False)


class UserScreenshotRegressions(unittest.TestCase):
    def test_big_compact_heading_is_not_the_only_title(self):
        m = parse_fixture("oversized_heading")
        self.assertEqual(m["title"], FIXTURES["oversized_heading"]["expected_title"])
        self.assertNotIn("HOANHTHAI", m["title"])
        self.assertEqual(m["author"], "")
        self.assertEqual(m["author_candidate"], "HOANHTHAI")
        self.assertEqual(m["status"], "needs_review")
        self.assertIn("qua", m["title"].split())
        self.assertIn(m["title"], " ".join(metadata_keywords(m)))
        self.assertTrue(m["can_search"])
        self.assertNotEqual(normalize_search_query(build_query(m)).casefold(), "hoanhthai sach")

    def test_oversized_heading_behavior_does_not_depend_on_known_book(self):
        fixture = copy.deepcopy(FIXTURES["oversized_heading"])
        fixture["results"][0]["rec_texts"] = ["SOMECOMPACTNAME", "con đường nhỏ", "qua", "đồi hoa trắng"]
        m = extract_metadata(fixture["results"], image_size=tuple(fixture["image_size"]))
        self.assertEqual(m["title"], "con đường nhỏ qua đồi hoa trắng")
        self.assertNotEqual(m["title"], "SOMECOMPACTNAME")
        self.assertEqual(m["author"], "")

    def test_short_ocr_fragments_stay_in_cohesive_title(self):
        m = parse_fixture("short_stacked_title")
        self.assertEqual(m["title"], "rp ròn cánh hc")
        self.assertEqual(m["author_candidate"], "Kawabata Yasunari")
        self.assertNotIn("rập", m["title"])
        self.assertNotIn("hạc", m["title"])
        self.assertEqual(m["status"], "needs_review")
        self.assertTrue(m["can_search"])
        self.assertIn("rp ròn cánh hc", " ".join(metadata_keywords(m)))
        self.assertNotIn("Bình chọn", m["title"])
        self.assertNotIn("Minh", m["title"])

    def test_shift_and_resize_do_not_change_title_selection(self):
        fixture = copy.deepcopy(FIXTURES["short_stacked_title"])
        fixture["image_size"] = [v * 2 for v in fixture["image_size"]]
        fixture["results"][0]["rec_boxes"] = [[v * 2 for v in box] for box in fixture["results"][0]["rec_boxes"]]
        m = extract_metadata(fixture["results"], image_size=tuple(fixture["image_size"]))
        self.assertEqual(m["title"], fixture["expected_title"])

    def test_ocr_array_order_does_not_override_coordinates(self):
        fixture = copy.deepcopy(FIXTURES["short_stacked_title"])
        page = fixture["results"][0]
        for key in ("rec_texts", "rec_scores", "rec_boxes"):
            page[key] = list(reversed(page[key]))
        m = extract_metadata(fixture["results"], image_size=tuple(fixture["image_size"]))
        self.assertEqual(m["title"], fixture["expected_title"])

    def test_isolated_consonant_fragment_is_not_a_book_title(self):
        m = extract_metadata([{"rec_texts": ["rp"], "rec_scores": [.99], "rec_boxes": [[50, 50, 130, 100]]}], image_size=(300, 450))
        self.assertEqual(m["title"], "")
        self.assertFalse(m["can_search"])
        self.assertEqual(build_query(m), "")

    def test_large_single_title_is_not_automatically_an_author(self):
        m = extract_metadata([{"rec_texts": ["BẦU TRỜI"], "rec_scores": [.99], "rec_boxes": [[20, 30, 290, 160]]}], image_size=(320, 500))
        self.assertEqual(m["title"], "BẦU TRỜI")
        self.assertEqual(m["author"], "")
        self.assertEqual(m.get("author_candidate", ""), "")

    def test_collection_only_abstains_instead_of_inventing_title(self):
        m = parse_fixture("collection_only")
        self.assertEqual(m["title"], "")
        self.assertEqual(m["status"], "insufficient")
        self.assertFalse(m["can_search"])
        self.assertEqual(metadata_keywords(m), [])
        self.assertEqual(build_query(m), "")
        with patch("serper_search.search_google") as search:
            ranked, attempted = search_book(m)
            search.assert_not_called()
        self.assertEqual(ranked, [])
        self.assertEqual(attempted, [])

    def test_user_can_supply_title_after_abstention(self):
        m = parse_fixture("collection_only")
        # This models an explicit user correction rather than inferring invisible text.
        m.update(title="Tên sách do người dùng nhập", title_fragments=["Tên sách do người dùng nhập"], can_search=True, status="candidate")
        self.assertIn("ten sach do nguoi dung nhap", normalize_search_query(build_query(m)).casefold())


if __name__ == "__main__":
    unittest.main()
