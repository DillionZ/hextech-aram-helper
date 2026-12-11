from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Sequence

if TYPE_CHECKING:
    from PIL import Image

from hextech_aram.models import Augment, AugmentMatch
from hextech_aram.ocr.capture import ScreenCapturer
from hextech_aram.ocr.matcher import match_three_cards

logger = logging.getLogger(__name__)


class AugmentOcrEngine:
    """Lazy-loaded RapidOCR engine for recognizing 3 Hextech augment cards."""

    def __init__(self) -> None:
        self._ocr: Any = None
        self._capturer: ScreenCapturer | None = None

    def _ensure_ocr(self) -> Any:
        if self._ocr is None:
            from rapidocr_onnxruntime import RapidOCR  # type: ignore

            self._ocr = RapidOCR()
        return self._ocr

    def _ensure_capturer(self) -> ScreenCapturer:
        if self._capturer is None:
            self._capturer = ScreenCapturer()
        return self._capturer

    def extract_text_lines(self, image: Image.Image) -> list[str]:
        """Run OCR on a PIL Image and return recognized text lines."""
        import numpy as np  # rapidocr_onnxruntime bundles numpy

        ocr = self._ensure_ocr()
        arr = np.array(image)
        result, _ = ocr(arr)
        if not result:
            return []
        lines: list[str] = []
        for item in result:
            # RapidOCR item format: [box, text, score]
            if len(item) >= 2 and isinstance(item[1], str) and item[1].strip():
                lines.append(item[1].strip())
        return lines

    def scan_screen_cards(
        self,
        regions: Sequence[Sequence[float]],
        augments: Sequence[Augment],
        preferred_tags: Sequence[str] | None = None,
    ) -> list[AugmentMatch]:
        """Capture 3 screen card regions, run OCR, and return ranked AugmentMatch items."""
        capturer = self._ensure_capturer()
        images = capturer.capture_card_regions(regions)
        cards_lines = [self.extract_text_lines(img) for img in images]
        return match_three_cards(cards_lines, augments, preferred_tags=preferred_tags)
