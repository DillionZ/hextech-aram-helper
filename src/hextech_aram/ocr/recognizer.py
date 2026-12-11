from __future__ import annotations

import json
import logging
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, Any, Sequence

if TYPE_CHECKING:
    from PIL import Image

from hextech_aram.models import Augment, AugmentMatch
from hextech_aram.ocr.capture import ScreenCapturer
from hextech_aram.ocr.layout import OcrItem, extract_card_titles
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

    def extract_items(self, image: Image.Image) -> list[OcrItem]:
        """Run OCR on a PIL Image and return items with bounding-box centers."""
        import numpy as np  # rapidocr_onnxruntime bundles numpy

        ocr = self._ensure_ocr()
        arr = np.array(image)
        result, _ = ocr(arr)
        if not result:
            return []

        items: list[OcrItem] = []
        for entry in result:
            # RapidOCR item format: [box, text, score]
            if len(entry) < 2 or not isinstance(entry[1], str):
                continue
            text = entry[1].strip()
            if not text:
                continue
            box = entry[0]
            try:
                xs = [float(pt[0]) for pt in box]
                ys = [float(pt[1]) for pt in box]
                cx = sum(xs) / max(1, len(xs))
                cy = sum(ys) / max(1, len(ys))
            except (TypeError, ValueError, IndexError):
                cx, cy = 0.0, 0.0
            try:
                score = float(entry[2]) if len(entry) >= 3 else 1.0
            except (TypeError, ValueError):
                score = 1.0
            items.append(OcrItem(text=text, cx=cx, cy=cy, score=score))
        return items

    def extract_text_lines(self, image: Image.Image) -> list[str]:
        """Run OCR on a PIL Image and return recognized text lines."""
        return [item.text for item in self.extract_items(image)]

    def scan_screen_cards(
        self,
        band: Sequence[float],
        augments: Sequence[Augment],
        preferred_tags: Sequence[str] | None = None,
        debug_dir: Path | None = None,
    ) -> list[AugmentMatch]:
        """Capture the 3-card screen band, extract 3 card titles, and match augments."""
        capturer = self._ensure_capturer()
        band_img = capturer.capture_band(band)
        items = self.extract_items(band_img)
        titles = extract_card_titles(items, band_width=float(band_img.width))

        if debug_dir is not None:
            self._save_debug_dump(debug_dir, band_img, items, titles)

        return match_three_cards(titles, augments, preferred_tags=preferred_tags)

    @staticmethod
    def _save_debug_dump(
        debug_dir: Path,
        band_img: Image.Image,
        items: Sequence[OcrItem],
        titles: Sequence[str],
    ) -> None:
        try:
            debug_dir.mkdir(parents=True, exist_ok=True)
            band_img.save(debug_dir / "last_scan.png", format="PNG")
            payload = {
                "band_size": [band_img.width, band_img.height],
                "chosen_titles": list(titles),
                "ocr_items": [asdict(it) for it in items],
            }
            (debug_dir / "last_scan.json").write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.debug("Failed to write OCR debug dump: %s", exc)
