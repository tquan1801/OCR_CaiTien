import unittest
from metadata_extractor import extract_metadata
from query_builder import build_query

class Regression(unittest.TestCase):
    def test_translated_cover(self):
        texts=['MATTHEW HUSSEY','NGUOI PHO HOP','Lê Hồng Phương Hạ (biên dịch)','của bạn đang đến','TÁC GIÁ','BESTSELLER DO','NEW YORK TIMES','BÌNH CHỌN','PORTABLE FAN','SPECIALIST']
        boxes=[[114,182,572,230],[8,221,676,510],[47,471,265,501],[272,470,650,575],[40,590,150,610],[40,615,180,635],[40,640,180,660],[40,665,140,685],[500,730,600,750],[500,755,600,775]]
        m=extract_metadata([dict(rec_texts=texts,rec_boxes=boxes,rec_scores=[.95]*len(texts))],image_size=(717,850))
        self.assertEqual(m['title'],'NGUOI PHO HOP của bạn đang đến')
        self.assertEqual(m['author'],'MATTHEW HUSSEY')
        self.assertNotIn('TÁC GIÁ',build_query(m))
    def test_bare_author_label(self):
        m=extract_metadata([dict(rec_texts=['TÁC GIÁ'],rec_scores=[.99],rec_boxes=[[0,0,100,30]])])
        self.assertFalse(m['author'])
        self.assertFalse(m['title'])
