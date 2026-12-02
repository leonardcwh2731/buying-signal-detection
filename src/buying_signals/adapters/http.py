"""Tiny stdlib HTTP helpers and the shared RapidAPI rate limiter."""

from __future__ import annotations

import json
import threading
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional


class TokenBucket:
    """Thread-safe token bucket: `rate` requests per `period` seconds, shared by all workers."""

    def __init__(self, rate: int, period: float = 60.0) -> None:
        self.rate, self.period = rate, period
        self._tokens = float(rate)
        self._last = time.monotonic()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        """Block until a token is free, then take it."""
        while True:
            with self._lock:
                now = time.monotonic()
                self._tokens = min(self.rate, self._tokens + (now - self._last) * self.rate
                                   / self.period)
                self._last = now
                if self._tokens >= 1:
                    self._tokens -= 1
                    return
            time.sleep(self.period / self.rate)


def get_json(url: str, params: Optional[Dict[str, str]] = None,
             headers: Optional[Dict[str, str]] = None, timeout: float = 8.0) -> Any:
    """GET and decode JSON."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def post_json(url: str, body: Any, headers: Optional[Dict[str, str]] = None,
              timeout: float = 60.0) -> Any:
    """POST a JSON body and decode the JSON reply."""
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))
