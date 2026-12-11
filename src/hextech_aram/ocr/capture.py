from __future__ import annotations

import logging
import sys
from typing import TYPE_CHECKING, Sequence

if TYPE_CHECKING:
    from PIL import Image

logger = logging.getLogger(__name__)


class ScreenCapturer:
    """Captures the desktop screen via DXGI (dxcam on Windows) with PIL fallback."""

    def __init__(self) -> None:
        self._camera = None
        if sys.platform == "win32":
            try:
                import dxcam  # type: ignore

                self._camera = dxcam.create(output_color="RGB")
            except Exception as exc:
                logger.info("dxcam unavailable, falling back to ImageGrab: %s", exc)
                self._camera = None

    def grab_full_screen(self) -> Image.Image:
        """Capture the primary monitor as a PIL RGB Image."""
        from PIL import Image, ImageGrab

        if self._camera is not None:
            frame = self._camera.grab()
            if frame is not None:
                return Image.fromarray(frame)
        return ImageGrab.grab().convert("RGB")

    def capture_band(self, band: Sequence[float]) -> Image.Image:
        """Capture full screen once and crop to normalized [x, y, w, h] band."""
        full = self.grab_full_screen()
        width, height = full.size
        rx, ry, rw, rh = [float(v) for v in band]
        left = max(0, int(rx * width))
        top = max(0, int(ry * height))
        right = min(width, max(left + 1, int((rx + rw) * width)))
        bottom = min(height, max(top + 1, int((ry + rh) * height)))
        return full.crop((left, top, right, bottom))

    def capture_card_regions(self, normalized_regions: Sequence[Sequence[float]]) -> list[Image.Image]:
        """Capture full screen once and crop each normalized [x, y, w, h] card region."""
        full = self.grab_full_screen()
        width, height = full.size
        crops: list[Image.Image] = []
        for region in normalized_regions:
            rx, ry, rw, rh = [float(v) for v in region]
            left = max(0, int(rx * width))
            top = max(0, int(ry * height))
            right = min(width, max(left + 1, int((rx + rw) * width)))
            bottom = min(height, max(top + 1, int((ry + rh) * height)))
            crops.append(full.crop((left, top, right, bottom)))
        return crops
