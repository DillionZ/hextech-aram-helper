from __future__ import annotations

import logging
import sys
import traceback
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from PySide6.QtWidgets import QApplication

from hextech_aram.config import AppConfig, default_data_dir
from hextech_aram.data.repository import DataRepository
from hextech_aram.lcu.client import LcuWatcher
from hextech_aram.models import LcuState
from hextech_aram.ocr.auto_monitor import AutoOcrMonitor
from hextech_aram.ui.main_window import OverlayWindow
from hextech_aram.ui.tray import TrayController, load_app_icon
from hextech_aram.win32.hotkey import GlobalHotkeyListener


def _setup_logging() -> None:
    log_dir = default_data_dir()
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "app.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
    )

    def _handle_exception(exc_type, exc_value, exc_tb) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        logging.critical(
            "Uncaught exception:\n%s",
            "".join(traceback.format_exception(exc_type, exc_value, exc_tb)),
        )

    sys.excepthook = _handle_exception


def main() -> int:
    _setup_logging()

    app = QApplication(sys.argv)
    # Force Fusion style so Windows native Vista theme never overrides QSS with white backgrounds
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)

    app_icon = load_app_icon()
    app.setWindowIcon(app_icon)

    config = AppConfig.load()
    repo = DataRepository()
    window = OverlayWindow(config=config, repo=repo)
    window.set_header_icon(app_icon)
    tray = TrayController(app=app, window=window)
    tray.show()
    window.show()

    auto_monitor = AutoOcrMonitor(
        engine=window.ocr_engine,
        get_scan_band=lambda: config.ocr_scan_band,
        get_augments=lambda: repo.augments,
        on_detected=lambda matches: window.auto_ocr_signal.emit(matches),
        interval_sec=config.auto_ocr_interval_sec,
    )
    auto_monitor.set_enabled(config.auto_ocr_enabled)
    window.bind_auto_ocr_toggle(auto_monitor.set_enabled)
    auto_monitor.start()

    def _on_lcu(state: LcuState) -> None:
        auto_monitor.set_in_progress(state.connected and state.phase in {"InProgress", "Reconnect"})
        window.lcu_state_signal.emit(state)

    lcu_watcher = LcuWatcher(on_state_changed=_on_lcu)
    lcu_watcher.start()

    hotkeys = GlobalHotkeyListener(
        on_toggle_overlay=lambda: window.toggle_requested.emit(),
        on_trigger_ocr=lambda: window.ocr_requested.emit(),
    )
    hotkeys.start()

    try:
        return app.exec()
    finally:
        hotkeys.stop()
        auto_monitor.stop()
        lcu_watcher.stop()
        window.shutdown_workers()
        window.save_geometry_to_config()


if __name__ == "__main__":
    raise SystemExit(main())
