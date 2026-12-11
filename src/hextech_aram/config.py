from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def default_data_dir() -> Path:
    """Return the user-writable directory for config, cache, and custom guides."""
    return Path.home() / ".hextech_aram_helper"


def default_scan_band() -> list[float]:
    """Normalized [x, y, w, h] band covering both 3-card and 4-card Hextech augment layouts."""
    return [0.10, 0.30, 0.80, 0.40]


_LEGACY_SCAN_BAND = [0.12, 0.30, 0.76, 0.40]


def default_card_regions() -> list[list[float]]:
    """Normalized [x, y, w, h] screen ratios calibrated for the 3 Hextech augment cards (16:9)."""
    return [
        [0.165, 0.415, 0.155, 0.140],
        [0.377, 0.415, 0.155, 0.140],
        [0.589, 0.415, 0.155, 0.140],
    ]


_LEGACY_CARD_REGIONS = [
    [0.19, 0.28, 0.19, 0.40],
    [0.405, 0.28, 0.19, 0.40],
    [0.62, 0.28, 0.19, 0.40],
]


@dataclass
class AppConfig:
    """Application settings persisted in config.json."""

    window_x: int = 80
    window_y: int = 80
    window_width: int = 460
    window_height: int = 720
    opacity: float = 0.94
    toggle_hotkey: str = "alt"
    ocr_hotkey: str = "f8"
    auto_ocr_enabled: bool = True
    auto_ocr_interval_sec: float = 1.5
    ocr_scan_band: list[float] = field(default_factory=default_scan_band)
    ocr_card_regions: list[list[float]] = field(default_factory=default_card_regions)
    last_synced_version: str = ""
    remote_data_base_url: str = "https://raw.githubusercontent.com/DillionZ/hextech-aram-helper/main/src/hextech_aram/data"

    @classmethod
    def load(cls, config_path: Path | None = None) -> AppConfig:
        """Load configuration from disk, returning defaults if missing or invalid."""
        path = config_path or (default_data_dir() / "config.json")
        if not path.exists():
            return cls()
        try:
            raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()

        defaults = cls()
        regions = raw.get("ocr_card_regions", defaults.ocr_card_regions)
        if not _valid_regions(regions) or regions == _LEGACY_CARD_REGIONS:
            regions = defaults.ocr_card_regions

        band = raw.get("ocr_scan_band", defaults.ocr_scan_band)
        if not _valid_band(band) or band == _LEGACY_SCAN_BAND:
            band = defaults.ocr_scan_band

        return cls(
            window_x=int(raw.get("window_x", defaults.window_x)),
            window_y=int(raw.get("window_y", defaults.window_y)),
            window_width=max(440, int(raw.get("window_width", defaults.window_width))),
            window_height=max(560, int(raw.get("window_height", defaults.window_height))),
            opacity=min(1.0, max(0.35, float(raw.get("opacity", defaults.opacity)))),
            toggle_hotkey=str(raw.get("toggle_hotkey", defaults.toggle_hotkey)),
            ocr_hotkey=str(raw.get("ocr_hotkey", defaults.ocr_hotkey)),
            auto_ocr_enabled=bool(raw.get("auto_ocr_enabled", defaults.auto_ocr_enabled)),
            auto_ocr_interval_sec=max(0.8, min(10.0, float(raw.get("auto_ocr_interval_sec", defaults.auto_ocr_interval_sec)))),
            ocr_scan_band=band,
            ocr_card_regions=regions,
            last_synced_version=str(raw.get("last_synced_version", defaults.last_synced_version)),
            remote_data_base_url=str(raw.get("remote_data_base_url", defaults.remote_data_base_url)),
        )

    def save(self, config_path: Path | None = None) -> Path:
        """Persist current configuration to disk."""
        path = config_path or (default_data_dir() / "config.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return path


def _valid_band(band: Any) -> bool:
    if not isinstance(band, list) or len(band) != 4:
        return False
    return all(isinstance(v, (int, float)) and 0.0 <= float(v) <= 1.0 for v in band)


def _valid_regions(regions: Any) -> bool:
    if not isinstance(regions, list) or len(regions) != 3:
        return False
    for item in regions:
        if not isinstance(item, list) or len(item) != 4:
            return False
        if not all(isinstance(v, (int, float)) and 0.0 <= float(v) <= 1.0 for v in item):
            return False
    return True
