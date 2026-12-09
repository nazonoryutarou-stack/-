import io
import json
import unittest
from unittest.mock import patch
import native_mt

class NativeTests(unittest.TestCase):
    def test_terms(self):
        body=native_mt.payload("조선로동당과 평양", "ko")
        self.assertIn("朝鮮労働党",body["messages"][0]["content"])
        self.assertIn("平壌",body["messages"][0]["content"])
    def test_validation(self):
        for text,lang in [("", "ko"),("a"*601,"ko"),("a","auto"),(None,"ko"),("a",[])]:
            with self.assertRaises(ValueError): native_mt.payload(text,lang)
    def test_japanese(self):
        self.assertEqual(native_mt.translate("日本語","ja")["text"],"日本語")
    def test_response(self):
        body={"choices":[{"message":{"content":"こんにちは。"},"finish_reason":"stop"}]}
        with patch.object(native_mt.OPENER,"open",return_value=io.BytesIO(json.dumps(body).encode())):
            self.assertEqual(native_mt.translate("안녕하세요","ko")["text"],"こんにちは。")
    def test_truncated(self):
        body={"choices":[{"message":{"content":"こんにちは"},"finish_reason":"length"}]}
        with patch.object(native_mt.OPENER,"open",return_value=io.BytesIO(json.dumps(body).encode())):
            with self.assertRaises(RuntimeError):native_mt.translate("안녕하세요","ko")
    def test_busy(self):
        with native_mt.LOCK:
            with self.assertRaises(RuntimeError):native_mt.translate("안녕하세요","ko")
if __name__=="__main__":
    unittest.main()
