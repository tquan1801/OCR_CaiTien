"""Approximate screenshot geometry, not original image OCR or browser latency."""
import unittest
import cv2
import numpy as np
from metadata_extractor import extract_metadata
from ocr_recovery import encode_preview
from query_builder import build_query


def parse(texts, boxes, size):
    return extract_metadata([dict(rec_texts=texts,rec_boxes=boxes,rec_scores=[.95]*len(texts))],image_size=size)


class NewRegressionTests(unittest.TestCase):
    def test_spaced_large_heading(self):
        m=parse(['HOANH THAI','tiếng tho dài','qua','rừng kim tuốc','NHA XUAT BẢN TRE'],[[128,264,580,399],[157,400,456,447],[187,451,268,490],[214,488,532,540],[200,670,330,690]],(716,720))
        self.assertEqual(m['title'],'tiếng tho dài qua rừng kim tuốc')
        self.assertEqual(m['author_candidate'],'HOANH THAI')
        self.assertIn('HOANH THAI',build_query(m))

    def test_split_author_and_stacked_title(self):
        m=parse(['Ocean','Vuong','Khánh Nguyễn dịch','một','thoáng','ta','rcr','nhân','gian','nhanama'],[[107,152,273,189],[112,191,270,229],[123,231,220,246],[249,502,321,538],[229,547,357,585],[279,589,319,620],[268,629,390,666],[277,702,360,732],[282,762,350,794],[260,850,335,864]],(716,880))
        self.assertEqual(m['title'],'một thoáng ta rcr nhân gian')
        self.assertEqual(m['author_candidate'],'Ocean Vuong')
        self.assertIn('Ocean Vuong',build_query(m))
        self.assertEqual(m['status'],'needs_review')

    def test_single_large_title_stays_title(self):
        m=parse(['BẦU TRỜI'],[[20,30,290,160]],(320,500))
        self.assertEqual(m['title'],'BẦU TRỜI')
        self.assertFalse(m['author_candidate'])

    def test_preview_resize_and_coordinates(self):
        img=np.zeros((2400,1200,3),dtype=np.uint8)
        preview=encode_preview(img,[{'rec_boxes':[[200,400,800,800]]}])
        decoded=cv2.imdecode(np.frombuffer(preview,np.uint8),cv2.IMREAD_COLOR)
        self.assertEqual(decoded.shape[:2],(900,450))
        self.assertGreater(int(decoded[150,150,1]),100)
        self.assertEqual(int(img.max()),0)

if __name__=='__main__': unittest.main()
