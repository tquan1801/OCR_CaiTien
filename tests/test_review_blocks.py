import unittest
from metadata_extractor import extract_metadata, metadata_keywords
from query_builder import build_query
from serper_search import normalize_search_query


class ReviewRegressionTest(unittest.TestCase):
    def cover(self, quotes=True):
        # OCR text transcribed from the user's screenshot. Boxes approximated
        # from the displayed preview, not original PaddleOCR output.
        texts=['nguyen nht ánh','"Mt tác phm giàu cm xúc và tuyt hay miêu tả',
               'nỗi buôn của tui mi lớn qua con mắt của mt thiu niên.',
               '—Nhà xuất bản CANARIA (Nhật Bản)','tôi thy','hoa vàng',
               'trên có xanh','t ru yn dài','HON','in ln t h 44','300.000','BẢN','PHIM','NHÀXUATBANTRE']
        if not quotes: texts[1]=texts[1].lstrip('"')
        boxes=[[116,72,558,186],[238,166,539,190],[176,181,535,205],
               [400,208,539,224],[396,255,544,318],[295,286,538,373],
               [256,348,540,411],[345,409,445,427],[480,429,520,445],
               [319,429,443,448],[463,444,534,468],[486,464,516,480],
               [480,546,505,558],[400,700,490,718]]
        return [{'rec_texts':texts,'rec_boxes':boxes,'rec_scores':[.818,.978,.943,.96,.994,.986,.945,.937,1,.94,.99,.99,.99,.95]}]

    def test_review_continuation(self):
        m=extract_metadata(self.cover(),image_size=(676,758))
        self.assertEqual(m['title'],'tôi thy hoa vàng trên có xanh')
        self.assertEqual(m['author'],'nguyen nht ánh')
        self.assertEqual([x['label'] for x in m['lines'] if x['index'] in (1,2)],['REVIEW','REVIEW'])
        self.assertEqual(normalize_search_query(build_query(m)).casefold(), 'toi thy hoa vang tren co xanh nguyen nht anh sach')
        self.assertNotIn('buôn', ' '.join(metadata_keywords(m)).casefold())

    def test_missing_both_quote_marks(self):
        m=extract_metadata(self.cover(False),image_size=(676,758))
        self.assertEqual(m['title'],'tôi thy hoa vàng trên có xanh')

    def test_short_quoted_title(self):
        m=extract_metadata([{'rec_texts':['“Không gia đình”'],'rec_scores':[.98],'rec_boxes':[[20,50,250,100]]}])
        self.assertEqual(m['title'],'“Không gia đình”')

    def test_long_quoted_title(self):
        title='“Những điều tôi muốn nói với con trước khi con lớn”'
        m=extract_metadata([{'rec_texts':[title],'rec_scores':[.98],'rec_boxes':[[20,50,250,100]]}])
        self.assertEqual(m['title'],title)

    def test_long_title_without_prose_style(self):
        title='Những điều tôi muốn nói với con trước khi con lớn.'
        m=extract_metadata([{'rec_texts':[title,'Nguyễn Văn An'],'rec_scores':[.98,.95],'rec_boxes':[[20,50,250,100],[30,10,200,25]]}])
        self.assertEqual(m['title'],title)

if __name__=='__main__': unittest.main()
