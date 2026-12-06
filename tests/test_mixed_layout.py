import unittest
from metadata_extractor import extract_metadata, metadata_keywords
from query_builder import build_query
from serper_search import normalize_search_query

class MixedLayoutTests(unittest.TestCase):
    def atomic(self):
        texts=['JAMES CLEAR','Vũ Phi Yên - Trn Qunh Như dich','atomic','THAY ĐỔI TÍ HON','habits','HIỆU QUẢ BẤT NGỜ','Tái bản lần 7','TẠO THÓI QUEN TỐT,','15','ĐÃ BAN TRÊN','BỎ THÓI QUEN XẤU','BẰNG PHƯƠNG PHÁP','ĐƠN GIẢN MÀ HIỆU QUẢ']
        boxes=[[235,123,438,154],[226,160,446,178],[91,200,592,335],[165,326,503,386],[101,360,582,548],[141,507,518,579],[308,591,376,608],[135,645,382,692],[415,664,494,757],[483,674,535,692],[152,685,367,729],[164,732,360,754],[149,752,375,778]]
        return [{'rec_texts':texts,'rec_boxes':boxes,'rec_scores':[.97]*len(texts)}]
    def test_atomic(self):
        m=extract_metadata(self.atomic(),image_size=(694,814))
        self.assertEqual(m['title'],'atomic habits')
        self.assertEqual(m['author'],'JAMES CLEAR')
        self.assertEqual(m['subtitle'],'THAY ĐỔI TÍ HON HIỆU QUẢ BẤT NGỜ')
        self.assertEqual(normalize_search_query(build_query(m)).casefold(), 'atomic habits james clear sach')
        self.assertNotIn('thói', ' '.join(metadata_keywords(m)).casefold())
    def test_textbook(self):
        texts=['BỘ GIÁO DC VÀ ĐÀO TO','GIÁO TRINH','TRIẾT HỌC','MÁC-LÊNIN','(Dành cho bc đi hc h không chuyên lý lun chính tr)','ST','NHÀ XUẤT BẢN CHÍNH TRỊ QUỐC GIA SỰ THẬT']
        boxes=[[309,140,540,170],[284,274,575,335],[299,370,562,437],[284,430,581,490],[222,492,648,526],[253,739,301,790],[301,756,632,784]]
        m=extract_metadata([{'rec_texts':texts,'rec_boxes':boxes,'rec_scores':[.95]*len(texts)}],image_size=(767,832))
        self.assertEqual(m['title'],'GIÁO TRINH TRIẾT HỌC MÁC-LÊNIN')
        self.assertEqual(m['institution'],texts[0]); self.assertEqual(m['audience'],texts[4]); self.assertEqual(m['author'],'')
        self.assertNotIn('Dành cho',build_query(m))
    def test_english_title_not_author(self):
        m=extract_metadata([{'rec_texts':['ATOMIC HABITS'],'rec_boxes':[[20,15,300,70]],'rec_scores':[.99]}],image_size=(320,450))
        self.assertEqual(m['title'],'ATOMIC HABITS'); self.assertEqual(m['author'],'')
if __name__=='__main__': unittest.main()
