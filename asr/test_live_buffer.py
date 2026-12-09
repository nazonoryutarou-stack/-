import unittest
from live_buffer import LiveBuffer


class TestLiveBuffer(unittest.TestCase):
    def test_order(self):
        q = LiveBuffer()
        q.put((0, 2, b'a', 'pause'))
        q.put((2, 4, b'b', 'pause'))
        q.finish()
        self.assertEqual([r[2] for r in q], [b'a', b'b'])

    def test_overload_visible(self):
        q = LiveBuffer(max_items=2)
        for i in range(4):
            q.put((i, i+1, b'x', 'limit'))
        q.finish()
        rows = list(q)
        self.assertEqual(rows[0][:4], (0, 2, b'', 'overload'))
        self.assertEqual(rows[0][4]['dropped_audio_seconds'], 2)
        self.assertEqual([r[0] for r in rows[1:]], [2, 3])

    def test_audio_budget(self):
        q = LiveBuffer(max_audio=3)
        q.put((0, 2, b'x', 'pause'))
        q.put((2, 8, b'y', 'pause'))
        q.finish()
        self.assertEqual(next(iter(q))[3], 'overload')

    def test_idle_coalescing(self):
        q = LiveBuffer()
        for i in range(5):
            q.put((i, i+1, b'', 'idle'))
        q.finish()
        self.assertEqual([r[:4] for r in q], [(0, 5, b'', 'idle')])

    def test_error_after_rows(self):
        q = LiveBuffer()
        q.put((0, 1, b'x', 'pause'))
        q.finish(ValueError('decoder'))
        it = iter(q)
        self.assertEqual(next(it)[2], b'x')
        with self.assertRaisesRegex(ValueError, 'decoder'):
            next(it)

    def test_thread(self):
        with LiveBuffer() as q:
            q.start((r for r in [(0, 1, b'x', 'pause')]))
            self.assertEqual(len(list(q)), 1)
        self.assertFalse(q.thread.is_alive())

    def test_queue_time(self):
        now = [10.0]
        q = LiveBuffer(clock=lambda: now[0])
        q.put((0, 1, b'x', 'pause'))
        now[0] = 11.25
        q.finish()
        self.assertEqual(next(iter(q))[4]['queue_seconds'], 1.25)


if __name__ == '__main__':
    unittest.main()
