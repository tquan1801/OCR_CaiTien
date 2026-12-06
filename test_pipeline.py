import unittest
from unittest.mock import patch
from metadata_extractor import extract_metadata, isbn_valid
from query_builder import build_queries
from result_ranker import rank_results
from serper_search import search_book

class PipelineTest(unittest.TestCase):
    def cover(self):
        return [{'rec_texts':['Nguyễn Nhật Ánh','CHO TÔI XIN','MỘT VÉ ĐI','TUỔI THƠ','Tái bản lần thứ 20','NXB Trẻ'], 'rec_scores':[.98]*6,'rec_boxes':[[30,10,250,30],[20,100,260,150],[20,155,260,205],[20,210,260,270],[30,350,250,370],[80,410,190,430]]}]
    def test_title(self):
        m=extract_metadata(self.cover(),use_ner=False,image_size=(300,450))
        self.assertEqual(m['title'],'CHO TÔI XIN MỘT VÉ ĐI TUỔI THƠ')
        self.assertEqual(m['author'],'Nguyễn Nhật Ánh')
        self.assertNotIn('Tái bản',build_queries(m)[0])
    def test_isbn(self):
        self.assertTrue(isbn_valid('9780306406157'))
        self.assertFalse(isbn_valid('9780306406158'))
    def test_empty(self):
        self.assertEqual(build_queries(extract_metadata([])),[])
    def test_numeric(self):
        m=extract_metadata([{'rec_texts':['1984'],'rec_scores':[.99]}],use_ner=False)
        self.assertEqual(m['title'],'1984')
    def test_rank(self):
        m=extract_metadata(self.cover(),use_ner=False)
        good={'title':m['title'],'snippet':m['author'],'link':'good'}
        bad={'title':'Tuyển tập Nguyễn Nhật Ánh','link':'bad'}
        self.assertEqual(rank_results([bad,good],m)[0]['link'],'good')
        with patch('serper_search.search_google',side_effect=[[bad],[good]]) as search:
            ranked,attempted=search_book(m,['a','b','c'])
            self.assertEqual(len(attempted),2)
            self.assertEqual(ranked[0]['link'],'good')

if __name__=='__main__': unittest.main()
