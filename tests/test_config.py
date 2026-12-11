from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from hextech_aram.config import AppConfig


class TestAppConfig(unittest.TestCase):
    def test_save_and_load_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig(window_x=120, window_y=240, opacity=0.85, last_synced_version="16.1.1")
            cfg.save(cfg_path)

            loaded = AppConfig.load(cfg_path)
            self.assertEqual(loaded.window_x, 120)
            self.assertEqual(loaded.window_y, 240)
            self.assertAlmostEqual(loaded.opacity, 0.85)
            self.assertEqual(loaded.last_synced_version, "16.1.1")
            self.assertEqual(len(loaded.ocr_card_regions), 3)


if __name__ == "__main__":
    unittest.main()
