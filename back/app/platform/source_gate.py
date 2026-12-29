"""Process-local source pacing and per-endpoint circuit breakers.

Durable task retry is handled by the task queue; no hidden network retry loop.
"""
from collections import defaultdict
from threading import Lock
import time


class SourceCoolingDown(RuntimeError):
    pass


class SourceGate:
    def __init__(self, *, interval=1.0, threshold=4, cooldown=120, clock=time.monotonic, sleep=time.sleep):
        if interval < 0 or threshold < 1 or cooldown <= 0:
            raise ValueError("invalid source policy")
        self.interval, self.threshold, self.cooldown = interval, threshold, cooldown
        self.clock, self.sleep = clock, sleep
        self.lock = Lock()
        self.next_start = 0.0
        self.failures = defaultdict(int)
        self.open_until = {}
        self.probing = set()

    def before(self, key):
        while True:
            with self.lock:
                now = self.clock()
                until = self.open_until.get(key)
                if until is not None and (now < until or key in self.probing):
                    raise SourceCoolingDown(f"{key}: source circuit open")
                delay = self.next_start - now
                if delay <= 0:
                    self.next_start = now + self.interval
                    if until is not None:
                        self.probing.add(key)
                    return
            self.sleep(delay)

    def success(self, key):
        with self.lock:
            self.failures.pop(key, None)
            self.open_until.pop(key, None)
            self.probing.discard(key)

    def failure(self, key):
        with self.lock:
            self.failures[key] += 1
            if self.failures[key] >= self.threshold or key in self.probing:
                self.open_until[key] = self.clock() + self.cooldown
            self.probing.discard(key)
