import unittest
from unittest.mock import patch
from metadata_extractor import extract_metadata, isbn_valid
from query_builder import build_query
from result_ranker import rank_results
from serper_search import search_book, normalize_search_query

class PipelineTest(unittest.TestCase):
    def cover(self):
        return [{'rec_texts':['Nguyễn Nhật Ánh','CHO TÔI XIN','MỘT VÉ ĐI','TUỔI THƠ','Tái bản lần thứ 20','NXB Trẻ'], 'rec_scores':[.98]*6,'rec_boxes':[[30,10,250,30],[20,100,260,150],[20,155,260,205],[20,210,260,270],[30,350,250,370],[80,410,190,430]]}]
    def test_title(self):
        m=extract_metadata(self.cover(),use_ner=False,image_size=(300,450))
        self.assertEqual(m['title'],'CHO TÔI XIN MỘT VÉ ĐI TUỔI THƠ')
        self.assertEqual(m['author'],'Nguyễn Nhật Ánh')
        self.assertNotIn('Tái bản',build_query(m))
    def test_isbn(self):
        self.assertTrue(isbn_valid('9780306406157'))
        self.assertFalse(isbn_valid('9780306406158'))
    def test_empty(self):
        self.assertEqual(build_query(extract_metadata([])), '')
    def test_numeric(self):
        m=extract_metadata([{'rec_texts':['1984'],'rec_scores':[.99]}],use_ner=False)
        self.assertEqual(m['title'],'1984')
    def test_rank(self):
        m=extract_metadata(self.cover(),use_ner=False)
        good={'title':m['title'],'snippet':m['author'],'link':'good'}
        bad={'title':'Tuyển tập Nguyễn Nhật Ánh','link':'bad'}
        self.assertEqual(rank_results([bad,good],m)[0]['link'],'good')
        with patch('serper_search.search_google',return_value=[bad,good]) as search:
            ranked,attempted=search_book(m)
            self.assertEqual(len(attempted),1)
            self.assertEqual(search.call_count,1)
            self.assertEqual(ranked[0]['link'],'good')

class RegressionTest(unittest.TestCase):
    def cover(self, recovered=False):
        # Legacy synthetic OCR regression; boxes are reconstructed/approximate, not original PaddleOCR JSON.
        texts=['"Mt tác phm giàu cm xúc và tuyt hay miêu tả','ni bun ca tui mi ln qua con mắt ca mt thiu niên."','—Nhà xuất bản CANARIA (Nhật Bản)','tôi thay','vàng','hoa','xanh','truyn dài','in ln th 44','300.000','BẢN','DACHUYÉKTHETHAKE','PHIM','NHÀXUATBANTRE']
        boxes=[[1277,950,3044,1112],[916,1035,3043,1205],[2230,1199,3029,1287],[2188,1476,3075,1866],[2212,1738,3004,2104],[1671,1770,2244,2037],[2239,2075,3045,2385],[1910,2390,2490,2470],[1730,2500,2490,2600],[2590,2500,3000,2700],[2720,2670,2930,2760],[2600,3100,2930,3160],[2670,3160,2840,3230],[2300,4200,3100,4300]]
        if recovered:
            texts[3]='tôi thấy'
            texts+=['nguyễn nhật ánh','trên cỏ']
            boxes += [[650,480,3050,870],[1450,2080,2230,2380]]
        return [{'rec_texts':texts,'rec_boxes':boxes,'rec_scores':[.96]*len(texts)}]
    def test_partial_cover(self):
        from metadata_extractor import metadata_keywords
        m=extract_metadata(self.cover(),use_ner=False,image_size=(3900,4800))
        self.assertEqual(m['title'],'tôi thay hoa vàng xanh')
        self.assertEqual(m['author'],'')
        self.assertNotIn('bản', ' '.join(metadata_keywords(m)).casefold())
        self.assertEqual(normalize_search_query(build_query(m)).casefold(), 'toi thay hoa vang xanh sach')
        ranked=rank_results([{'title':'Hoa vàng trang trí','link':'wrong'},{'title':'Tôi thấy hoa vàng trên cỏ xanh - Nguyễn Nhật Ánh','link':'right'}],m)
        self.assertEqual(ranked[0]['link'],'right')
        self.assertFalse(ranked[0]['strong_match'])
    def test_recovered_cover(self):
        m=extract_metadata(self.cover(True),use_ner=False,image_size=(3900,4800))
        self.assertEqual(m['title'],'tôi thấy hoa vàng trên cỏ xanh')
        self.assertEqual(m['author'],'nguyễn nhật ánh')
    def test_merge(self):
        from ocr_recovery import merge_detections
        rows=[{'text':'hoa','score':.99,'box':[0,0,60,40]},{'text':'hoa','score':.90,'box':[1,1,61,41]},{'text':'vàng','score':.99,'box':[60,0,130,40]}]
        self.assertEqual([r['text'] for r in merge_detections(rows)],['hoa','vàng'])

if __name__=='__main__': unittest.main()
