from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Sequence

from hextech_aram.models import Augment, AugmentMatch
from hextech_aram.ocr.recognizer import AugmentOcrEngine

logger = logging.getLogger(__name__)


class AutoOcrMonitor:
    """
    Background monitor that periodically scans the 3 augment card regions while
    a match is InProgress and emits matches only when at least 2 valid augments
    are detected and differ from the previous detection.
    """

    def __init__(
        self,
        engine: AugmentOcrEngine,
        get_regions: Callable[[], Sequence[Sequence[float]]],
        get_augments: Callable[[], Sequence[Augment]],
        on_detected: Callable[[list[AugmentMatch]], None],
        interval_sec: float = 1.5,
    ) -> None:
        self._engine = engine
        self._get_regions = get_regions
        self._get_augments = get_augments
        self._on_detected = on_detected
        self._interval_sec = max(0.8, float(interval_sec))

        self._enabled = False
        self._in_progress = False
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_signature: tuple[str, ...] = ()
        self._last_emit_ts = 0.0

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)

    def set_in_progress(self, in_progress: bool) -> None:
        self._in_progress = bool(in_progress)
        if not in_progress:
            self._last_signature = ()

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="AutoOcrMonitor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    def _run(self) -> None:  # pragma: no cover - screen capture loop
        while not self._stop_event.is_set():
            if self._enabled and self._in_progress:
                try:
                    matches = self._engine.scan_screen_cards(
                        self._get_regions(),
                        self._get_augments(),
                    )
                    valid_names = tuple(m.augment.name if m.augment else "" for m in matches)
                    recognized_count = sum(1 for n in valid_names if n)
                    now = time.monotonic()
                    if recognized_count >= 2 and (
                        valid_names != self._last_signature or (now - self._last_emit_ts) > 12.0
                    ):
                        self._last_signature = valid_names
                        self._last_emit_ts = now
                        self._on_detected(matches)
                except Exception as exc:
                    logger.debug("AutoOcrMonitor scan skipped: %s", exc)
            self._stop_event.wait(self._interval_sec)
