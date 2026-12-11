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
    Background monitor that periodically scans the 3-card screen band while
    a match is InProgress and emits matches when at least 2 card titles are
    detected and differ from the previous detection.
    """

    def __init__(
        self,
        engine: AugmentOcrEngine,
        get_scan_band: Callable[[], Sequence[float]],
        get_augments: Callable[[], Sequence[Augment]],
        on_detected: Callable[[list[AugmentMatch]], None],
        interval_sec: float = 1.5,
    ) -> None:
        self._engine = engine
        self._get_scan_band = get_scan_band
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
                        self._get_scan_band(),
                        self._get_augments(),
                    )
                    # Require at least 2 real Hextech augments matched (from all 242 Guofu augments)
                    # so floating chat, player names, or kill banners never falsely trigger during fights.
                    aug_sig = tuple(m.augment.name if m.augment is not None else "" for m in matches)
                    matched_count = sum(1 for name in aug_sig if name)
                    now = time.monotonic()
                    if matched_count >= 2 and (
                        aug_sig != self._last_signature or (now - self._last_emit_ts) > 12.0
                    ):
                        self._last_signature = aug_sig
                        self._last_emit_ts = now
                        self._on_detected(matches)
                except Exception as exc:
                    logger.debug("AutoOcrMonitor scan skipped: %s", exc)
            self._stop_event.wait(self._interval_sec)
