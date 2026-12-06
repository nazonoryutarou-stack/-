import unittest
from guide import parse_record

class GuideTests(unittest.TestCase):
    def test_rows(self):
        html='<h2>2026년 09월 25일 (금)</h2><table><tr><th>시간</th><th>방송순서</th></tr><tr><td>17:27</td><td>&lt;만화영화&gt; 제목</td></tr><tr><td>9:15</td><td>뉴스</td></tr></table>'
        self.assertEqual(parse_record(html,'2026-09-25'),[{'time':'09:15','title':'뉴스'},{'time':'17:27','title':'<만화영화> 제목'}])
    def test_wrong_date(self):
        with self.assertRaises(ValueError):
            parse_record('<h2>2026년 09월 24일</h2><tr><td>09:00</td><td>뉴스</td></tr>','2026-09-25')
    def test_empty(self):
        with self.assertRaises(ValueError):
            parse_record('<h2>2026년 09월 25일</h2>','2026-09-25')
    def test_duplicates(self):
        html='<h2>2026년 9월 25일</h2>'+'<tr><td>09:00</td><td>뉴스</td></tr>'*2
        self.assertEqual(len(parse_record(html,'2026-09-25')),1)
if __name__=='__main__':
    unittest.main()
