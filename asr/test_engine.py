import unittest
from engine import parse_whisper,parse_sense,stamp,write_results,probe_ffmpeg,parse_sense_batch
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
import tempfile,json
class TestASR(unittest.TestCase):
    def test_ffmpeg_link_failure(self):
        with patch("engine.subprocess.run",return_value=SimpleNamespace(returncode=1,stderr="CANNOT LINK EXECUTABLE",stdout="")):
            self.assertEqual(probe_ffmpeg("/bin/ffmpeg"),(False,"CANNOT LINK EXECUTABLE"))
    def test_ffmpeg_missing(self):
        self.assertFalse(probe_ffmpeg(None)[0])
    def test_whisper(self):
        d={"transcription":[{"offsets":{"from":1000,"to":2500},"text":" テスト "}]}
        self.assertEqual(parse_whisper(d,2),[{"start":1.0,"end":2.0,"text":"テスト"}])
    def test_sense(self):
        self.assertEqual(parse_sense('log\n{"text":"안녕하세요"}\n',4)[0]["end"],4)
        with self.assertRaises(ValueError):parse_sense("missing",1)
    def test_sense_batch(self):
        rows=parse_sense_batch('log\n{"text":"日本語"}\n{"text":""}\n{"text":"한국어"}',[2,3,4])
        self.assertEqual([r[0]["text"] if r else "" for r in rows],["日本語","","한국어"])
        self.assertEqual(rows[2][0]["end"],4)
        with self.assertRaises(ValueError):parse_sense_batch('{"text":"x"}',[1,2])
    def test_stamp(self):
        self.assertEqual(stamp(3661.125,True),"01:01:01,125")
    def test_files(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"test"
            state={"segments":[{"start":0,"end":1,"text":"字幕"}]}
            write_results(p,state)
            self.assertIn("00:00:00,000 --> 00:00:01,000",Path(str(p)+".srt").read_text())
            self.assertEqual(json.loads(Path(str(p)+".json").read_text()),state)
if __name__=="__main__":unittest.main()
