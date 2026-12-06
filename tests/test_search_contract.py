"""No live Serper calls; verify local scoring, phrase selection and one-call contract."""
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from keywords import local_tfidf_scores, select_keyword_phrases, tokenize_line
from query_builder import build_query, build_queries


class LocalKeywordTests(unittest.TestCase):
    def test_local_idf_and_single_line_tf(self):
        single = local_tfidf_scores(["hoa hoa vàng"])
        self.assertAlmostEqual(single["hoa"], 1 + math.log(2))
        self.assertEqual(single["vàng"], 1)
        several = local_tfidf_scores(["hoa vàng", "hoa xanh", "hoa cỏ"])
        self.assertEqual(several["hoa"], 1)
        self.assertAlmostEqual(several["vàng"], 1 + math.log(4/2))
        self.assertEqual(local_tfidf_scores(["", "   "]), {})

    def test_title_tokens_not_destructively_filtered(self):
        self.assertEqual(tokenize_line("Cho tôi xin một vé 1984 rp hc"),
                         ("cho", "tôi", "xin", "một", "vé", "1984", "rp", "hc"))

    def test_keyword_count_not_fixed_to_top_k(self):
        short = {"title": "1984", "title_fragments": ["1984"]}
        fragments = ["Bầu trời xanh", "Dòng sông dài", "Rừng cây biếc",
                     "Cánh đồng vàng", "Ngọn núi cao", "Ánh trăng sáng"]
        long = {"title": " ".join(fragments), "title_fragments": fragments}
        self.assertEqual(select_keyword_phrases(short), ["1984"])
        self.assertGreater(len(select_keyword_phrases(long)), 4)

    def test_context_keeps_short_fragments_and_connector(self):
        fragments = ["rp", "ròn", "cánh", "hc"]
        metadata = {"title": " ".join(fragments), "title_fragments": fragments,
                    "author_candidate": "Kawabata Yasunari", "author_evidence": "camelcase_heading",
                    "status": "needs_review", "can_search": True}
        phrases = select_keyword_phrases(metadata)
        self.assertIn("rp ròn cánh hc", phrases)
        self.assertIn("Kawabata Yasunari", phrases)
        self.assertEqual(build_query(metadata), "rp ròn cánh hc Kawabata Yasunari sách")
        parts = ["tiếng th dài", "qua", "rừng kim tuác"]
        metadata.update(title=" ".join(parts), title_fragments=parts)
        self.assertIn("tiếng th dài qua rừng kim tuác", select_keyword_phrases(metadata))

    def test_only_evidenced_author_candidate_is_used(self):
        metadata = {"title": "Tên tác phẩm", "author_candidate": "UNKNOWN NAME"}
        self.assertNotIn("UNKNOWN", build_query(metadata))

    def test_full_title_anchor_even_if_display_keywords_differ(self):
        metadata = {"title": "Một tên sách đầy đủ với tất cả thành phần", "author": "Nguyễn Văn An"}
        self.assertIn(metadata["title"], build_query(metadata, ["sách"]))
        self.assertEqual(len(build_queries(metadata)), 1)

    def test_manual_title_edit_does_not_reuse_old_ocr_fragments(self):
        metadata = {"title": "Tên sách đã sửa", "title_fragments": ["Tên sách sai"]}
        self.assertEqual(select_keyword_phrases(metadata), ["Tên sách đã sửa"])

    def test_insufficient_or_empty_metadata_does_not_make_generic_query(self):
        for metadata in ({}, {"title": ""}, {"title": "sách"},
                         {"title": "BLOOM COLLECTION", "can_search": False},
                         {"title": "BLOOM COLLECTION", "status": "insufficient"}):
            self.assertEqual(build_query(metadata), "")
            self.assertEqual(build_queries(metadata), [])

    def test_manually_valid_isbn_overrides_unknown_title_status(self):
        metadata = {"title": "BLOOM COLLECTION", "status": "insufficient",
                    "can_search": True, "isbn": "978-0-306-40615-7"}
        self.assertEqual(build_query(metadata), '"9780306406157" sách')
        metadata["can_search"] = False
        self.assertEqual(build_query(metadata), "")

    def test_valid_isbn_is_an_anchor(self):
        self.assertEqual(build_query({"isbn": "978-0-306-40615-7"}), '"9780306406157" sách')
        self.assertEqual(build_query({"isbn": "978-0-306-40615-8"}), "")


class OneSearchTests(unittest.TestCase):
    def setUp(self):
        # Optional dependency imports occur here so pure keyword tests can still
        # be run alone in a minimal environment.
        import serper_search
        self.search = serper_search

    def test_accent_normalization_preserves_hyphens_and_english(self):
        self.assertEqual(self.search.normalize_search_query("  ĐẠI   Việt Mác-Lênin  "),
                         "DAI Viet Mac-Lenin")
        self.assertEqual(self.search.normalize_search_query("ATOMIC HABITS"), "ATOMIC HABITS")

    def test_unicode_normalization_preserves_non_latin_marks(self):
        self.assertEqual(self.search.normalize_search_query("Việt Nam が ギリシャ"),
                         "Viet Nam が ギリシャ")
        self.assertEqual(self.search.normalize_search_query("Vie\u0323\u0302t"), "Viet")

    def test_single_logical_query_with_duplicate_result_links(self):
        metadata = {"title": "Tôi thấy hoa vàng", "author": "Nguyễn Nhật Ánh"}
        records = [{"title": "Tôi thấy hoa vàng", "link": "https://example.com/book", "snippet": "Nguyễn Nhật Ánh"}]
        with patch.object(self.search, "search_google", return_value=records+records) as request:
            ranked, attempted = self.search.search_book(metadata)
        self.assertEqual(request.call_count, 1)
        self.assertEqual(len(attempted), 1)
        self.assertEqual(len(ranked), 1)
        self.assertEqual(attempted[0], "Toi thay hoa vang Nguyen Nhat Anh sach")

    def test_insufficient_metadata_makes_no_request(self):
        with patch.object(self.search, "search_google") as request:
            ranked, attempted = self.search.search_book({"title": "BLOOM COLLECTION", "can_search": False})
        request.assert_not_called()
        self.assertEqual((ranked, attempted), ([], []))

    def test_single_http_call_and_cache_reuse(self):
        response = Mock()
        response.json.return_value = {"organic": [{"title": "Sách", "link": "https://example.com/book"}]}
        with tempfile.TemporaryDirectory() as folder, \
             patch.object(self.search, "CACHE_DIR", Path(folder)), \
             patch.dict("os.environ", {"SERPER_API_KEY": "unit-test-placeholder"}), \
             patch.object(self.search.requests, "post", return_value=response) as request:
            first = self.search.search_google("Dế Mèn", use_cache=True)
            second = self.search.search_google("De Men", use_cache=True)
            self.assertEqual(request.call_count, 1)
            self.assertEqual(first, second)
            self.assertEqual(request.call_args.kwargs["json"]["q"], "De Men")
            self.assertEqual(len(list(Path(folder).glob("*.json"))), 1)

    def test_http_failure_is_not_retried(self):
        with patch.dict("os.environ", {"SERPER_API_KEY": "unit-test-placeholder"}), \
             patch.object(self.search.requests, "post", side_effect=self.search.requests.Timeout("test timeout")) as request:
            with self.assertRaises(self.search.requests.Timeout):
                self.search.search_book({"title": "Tên tác phẩm"}, use_cache=False)
        self.assertEqual(request.call_count, 1)


if __name__ == "__main__":
    unittest.main()
