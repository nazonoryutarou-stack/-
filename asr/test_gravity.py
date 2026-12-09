import tempfile
import unittest
from pathlib import Path
from gravity import choose


class GravityTests(unittest.TestCase):
    def test_whisper(self):
        cfg = {"whisper":{"ready":True},"sensevoice":{"ready":False}}
        self.assertIn("whisper", choose("fast",cfg,Path("/missing"),False))
        self.assertIn("30", choose("whisper",cfg,Path("/missing"),False))
    def test_sense(self):
        cfg = {"whisper":{"ready":True},"sensevoice":{"ready":True}}
        self.assertIn("--group",choose("fast",cfg,Path("/missing"),False))
        with tempfile.TemporaryDirectory() as d:
            w=Path(d)/"worker"
            w.touch()
            w.chmod(0o700)
            self.assertEqual(choose("fast",cfg,w,False),["--preset","balanced"])
    def test_no_backend(self):
        cfg = {"whisper":{"ready":False},"sensevoice":{"ready":False}}
        with self.assertRaises(ValueError):
            choose("fast",cfg,Path("/missing"),False)
    def test_npu(self):
        with self.assertRaises(ValueError):
            choose("npu",{},Path("/missing"),False)
        self.assertEqual(choose("npu",{},Path("/missing"),True),["--backend","qnn","--chunk","5"])
