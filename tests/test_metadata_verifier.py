import unittest
from metadata_verifier import suggest_metadata, title_similarity
from result_ranker import rank_results

class VerifyTest(unittest.TestCase):
    def test_de_men(self):
        m={'title':'D Mèn phiu lưu ký','author':'TÔ HOÀI'}
        results=[{'title':'Dế Mèn phiêu lưu ký - Tô Hoài | Nhà sách','link':'https://example.com/a','snippet':'Tác giả Tô Hoài'}]
        self.assertEqual(suggest_metadata(m,results)['title'],'Dế Mèn phiêu lưu ký')
    def test_dai_viet(self):
        m={'title':'DAIVIT SÚKY TOÀNTHU','author':''}
        results=[{'title':'Đại Việt sử ký toàn thư | Nhà sách A','link':'https://example.com/a'},{'title':'Sách Đại Việt sử ký toàn thư - Nhà sách B','link':'https://example.org/b'}]
        self.assertEqual(suggest_metadata(m,results)['title'],'Đại Việt sử ký toàn thư')
        self.assertEqual(rank_results([{'title':'Toàn thư sách khác','link':'bad'}]+results,m)[0]['link'],'https://example.com/a')
    def test_same_domain(self):
        m={'title':'DAIVIT SÚKY TOÀNTHU'}
        r=[{'title':'Đại Việt sử ký toàn thư','link':'https://a.example.com/a'},{'title':'Đại Việt sử ký toàn thư','link':'https://b.example.com/b'}]
        self.assertIsNone(suggest_metadata(m,r))
    def test_wrong_author(self):
        self.assertIsNone(suggest_metadata({'title':'D Mèn phiu lưu ký','author':'TÔ HOÀI'},[{'title':'Dế Mèn phiêu lưu ký - Nguyễn Văn A','link':'https://example.com/a'}]))
    def test_numbers(self):
        self.assertEqual(title_similarity('Harry Potter 1','Harry Potter 2'),0)
    def test_short(self):
        self.assertIsNone(suggest_metadata({'title':'1984'},[{'title':'1984','link':'https://example.com/a'},{'title':'1984','link':'https://example.org/b'}]))
    def test_no_results(self):
        self.assertIsNone(suggest_metadata({'title':'D Mèn phiu lưu ký'},[]))
