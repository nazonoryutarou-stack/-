import math
import struct
import unittest
from live_segments import utterances, FRAME, RATE

def silence(n):
    return [bytes(FRAME*2)]*n

def sound(n):
    # Non-stationary synthetic signal; not a speech recognition quality test.
    return [struct.pack("<"+"h"*FRAME,*[int((4000+i*23)*math.sin(2*math.pi*(180+i*13)*j/RATE)) for j in range(FRAME)]) for i in range(n)]

class TestLiveSegments(unittest.TestCase):
    def test_silence(self):
        rows=list(utterances(silence(120)))
        self.assertTrue(rows)
        self.assertFalse(any(r[2] for r in rows))
    def test_pause(self):
        rows=[r for r in utterances(silence(50)+sound(40)+silence(30)) if r[2]]
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0][3],"pause")
        self.assertGreaterEqual(rows[0][0],0.8)
        self.assertAlmostEqual(rows[0][1]-rows[0][0],len(rows[0][2])/(2*RATE),places=6)
    def test_max_length(self):
        rows=[r for r in utterances(sound(300),5) if r[2]]
        self.assertTrue(rows)
        self.assertTrue(all(len(r[2])<=160000 for r in rows))
        self.assertTrue(all(a[1]<=b[0] for a,b in zip(rows,rows[1:])))
    def test_tone(self):
        tone=struct.pack("<"+"h"*FRAME,*[int(4000*math.sin(2*math.pi*1000*j/RATE)) for j in range(FRAME)])
        self.assertFalse(any(r[2] for r in utterances([tone]*150)))
if __name__=="__main__": unittest.main()
