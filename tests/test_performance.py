import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import cv2
import numpy as np
from keywords import term_scores, _corpus_df, tokenize_line
from ocr_recovery import recognize_cover
from serper_search import search_book


class FastPipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'cover.png'
        cv2.imwrite(str(self.path), np.zeros((2000, 1000, 3), dtype=np.uint8))

    def tearDown(self):
        self.tmp.cleanup()

    def ocr(self, complete=True):
        model = Mock()
        texts = ['Nguyễn Nhật Ánh', 'Tôi thấy hoa vàng', 'trên cỏ xanh'] if complete else ['Tôi thấy hoa vàng']
        boxes = [[70,100,400,140],[60,350,600,450],[60,460,600,560]] if complete else [[60,350,600,450]]
        model.predict.return_value = [{'rec_texts':texts,'rec_boxes':boxes,'rec_scores':[.99]*len(texts)}]
        return model

    def test_fast_single_pass_and_resize(self):
        model=self.ocr(); stats={}
        result,img,_=recognize_cover(model,self.path,stats=stats)
        self.assertEqual(model.predict.call_count,1)
        self.assertEqual(stats['ocr_calls'],1)
        self.assertEqual(model.predict.call_args.args[0].shape[:2],(1400,700))
        self.assertEqual(img.shape[:2],(2000,1000))
        self.assertEqual(result[0]['rec_boxes'][0],[100,143,571,200])

    def test_adaptive_stops_after_good_first_pass(self):
        model=self.ocr(); stats={}
        recognize_cover(model,self.path,recovery=True,stats=stats)
        self.assertEqual(model.predict.call_count,1)

    def test_adaptive_capped_at_three(self):
        model=self.ocr(False); stats={}
        recognize_cover(model,self.path,recovery=True,stats=stats)
        self.assertEqual(model.predict.call_count,3)
        self.assertEqual(stats['ocr_calls'],3)

    def test_tfidf_matches_reference(self):
        # sklearn is only an optional reference in this test, not needed at runtime.
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
        except ImportError:
            self.skipTest('optional sklearn reference missing')
        corpus=['hoa vang','hoa xanh','co xanh','sach','tac gia','hoa vang']
        doc='hoa hoa vang co xanh'
        v=TfidfVectorizer(tokenizer=str.split, token_pattern=None, lowercase=False, sublinear_tf=True)
        row=v.fit_transform(corpus+[doc])[-1]
        expected={v.get_feature_names_out()[i]:s for i,s in zip(row.indices,row.data)}
        _corpus_df.cache_clear()
        actual=term_scores(doc,corpus)
        for t in expected: self.assertAlmostEqual(actual[t],expected[t],places=12)
        term_scores('hoa xanh',corpus)
        self.assertEqual(_corpus_df.cache_info().hits,1)
        term_scores(doc,corpus+['new title'])
        self.assertEqual(_corpus_df.cache_info().misses,2)

    def test_token_cache(self):
        tokenize_line.cache_clear()
        tokenize_line('hoa vàng'); tokenize_line('hoa vàng')
        self.assertEqual(tokenize_line.cache_info().hits,1)

    def test_default_search_one_call(self):
        with patch('serper_search.search_google',return_value=[]) as search:
            _,attempted=search_book({'title':'abc'},['a','b','c'])
            self.assertEqual(search.call_count,1)
            self.assertEqual(attempted,['a'])
