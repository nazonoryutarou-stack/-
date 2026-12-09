"""Bounded asynchronous live decoding; reports overload instead of hiding it."""
from collections import deque
from threading import Condition, Thread
import time


class LiveBuffer:
    def __init__(self, max_audio=24, max_items=32, clock=time.monotonic):
        self.max_audio = max_audio
        self.max_items = max_items
        self.clock = clock
        self.cv = Condition()
        self.items = deque()
        self.gap = None
        self.done = False
        self.closed = False
        self.error = None
        self.process = None
        self.thread = None
        self.latest = 0.0
        self.dropped = 0.0

    def register(self, process):
        with self.cv:
            self.process = process
            if self.closed and process.poll() is None:
                process.terminate()

    def put(self, row):
        start, end, pcm, reason = row
        with self.cv:
            if self.closed:
                return False
            self.latest = max(self.latest, end)
            if reason == "idle" and self.items and self.items[-1][0][3] == "idle":
                old, _ = self.items.pop()
                row = (old[0], end, b"", "idle")
            self.items.append((row, self.clock()))
            while len(self.items) > 1 and (len(self.items) > self.max_items or self.latest - self.items[0][0][1] > self.max_audio):
                (a, b, data, _), _ = self.items.popleft()
                if data:
                    self.dropped += b - a
                    self.gap = (self.gap[0] if self.gap else a, b)
            self.cv.notify()
            return True

    def finish(self, error=None):
        with self.cv:
            self.done = True
            self.error = error
            self.cv.notify_all()

    def start(self, stream):
        def produce():
            error = None
            try:
                for row in stream:
                    if not self.put(row):
                        break
            except Exception as exc:
                error = exc
            finally:
                try:
                    stream.close()
                except Exception as exc:
                    error = error or exc
                self.finish(error)
        self.thread = Thread(target=produce, name="live-audio-decoder", daemon=True)
        self.thread.start()
        return self

    def __iter__(self):
        while True:
            with self.cv:
                self.cv.wait_for(lambda: self.closed or self.done or self.items or self.gap)
                if self.closed:
                    return
                if self.gap:
                    a, b = self.gap
                    self.gap = None
                    row, queued = (a, b, b"", "overload"), self.clock()
                elif self.items:
                    row, queued = self.items.popleft()
                elif self.error:
                    raise self.error
                else:
                    return
                stats = {"queue_seconds": round(max(0, self.clock()-queued), 3),
                         "buffered_audio_seconds": round(max(0, self.latest-row[1]), 3),
                         "dropped_audio_seconds": round(self.dropped, 3)}
            yield (*row, stats)

    def close(self):
        with self.cv:
            self.closed = True
            if self.process is not None and self.process.poll() is None:
                try:
                    self.process.terminate()
                except ProcessLookupError:
                    pass
            self.cv.notify_all()
        if self.thread:
            self.thread.join(timeout=4)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
