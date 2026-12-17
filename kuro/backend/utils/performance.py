from collections import deque
import time


class PerformanceMonitor:
    """Tracks rolling FPS and per-frame processing latency in milliseconds."""

    def __init__(self, window_size: int = 30) -> None:
        self._frame_times: deque[float] = deque(maxlen=window_size)
        self._latencies_ms: deque[float] = deque(maxlen=window_size)
        self._last_tick: float | None = None

    def start_frame(self) -> float:
        return time.perf_counter()

    def end_frame(self, start_time: float) -> None:
        now = time.perf_counter()
        self._latencies_ms.append((now - start_time) * 1000.0)
        if self._last_tick is not None:
            dt = now - self._last_tick
            if dt > 0:
                self._frame_times.append(dt)
        self._last_tick = now

    @property
    def fps(self) -> float:
        if not self._frame_times:
            return 0.0
        avg_dt = sum(self._frame_times) / len(self._frame_times)
        return round(1.0 / avg_dt, 1) if avg_dt > 0 else 0.0

    @property
    def latency_ms(self) -> float:
        if not self._latencies_ms:
            return 0.0
        return round(sum(self._latencies_ms) / len(self._latencies_ms), 2)
