from __future__ import annotations

import json
from time import perf_counter

from fastapi import Response


class StepTimer:
    def __init__(self) -> None:
        self._start = perf_counter()
        self._last = self._start
        self.timings: dict[str, float | int] = {}

    def mark(self, name: str) -> None:
        now = perf_counter()
        self.timings[name] = round((now - self._last) * 1000, 3)
        self._last = now

    def finish(self) -> dict[str, float | int]:
        self.timings["total_ms"] = round((perf_counter() - self._start) * 1000, 3)
        return self.timings


def attach_timings_headers(response: Response, timings: dict[str, float | int]) -> None:
    response.headers["X-Total-Time-Ms"] = str(timings.get("total_ms", "0"))
    response.headers["X-Debug-Timings"] = json.dumps(timings, ensure_ascii=False)
