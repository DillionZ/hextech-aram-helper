from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from hextech_aram.config import default_data_dir
from hextech_aram.ui.main_window import OverlayWindow


def _build_hextech_icon() -> QIcon:
    pixmap = QPixmap(32, 32)
    pixmap.fill(QColor("#0A1428"))
    painter = QPainter(pixmap)
    painter.setPen(QColor("#C89B3C"))
    painter.drawRect(1, 1, 29, 29)
    painter.setPen(QColor("#0AC8B9"))
    painter.drawText(pixmap.rect(), 0x0084, "H")  # Qt.AlignCenter
    painter.end()
    return QIcon(pixmap)


class TrayController:
    """Manages the Windows/macOS system tray icon and context menu."""

    def __init__(self, app: QApplication, window: OverlayWindow) -> None:
        self._app = app
        self._window = window
        self.tray = QSystemTrayIcon(_build_hextech_icon(), parent=app)
        self.tray.setToolTip("海克斯大乱斗助手")

        menu = QMenu()

        toggle_action = QAction("显示 / 隐藏悬浮窗 (Alt)", menu)
        toggle_action.triggered.connect(self._window.toggle_visibility)
        menu.addAction(toggle_action)

        ocr_action = QAction("识别当前海克斯 (F8)", menu)
        ocr_action.triggered.connect(self._window.trigger_ocr_scan)
        menu.addAction(ocr_action)

        sync_action = QAction("同步最新官方版本数据", menu)
        sync_action.triggered.connect(self._window.trigger_data_sync)
        menu.addAction(sync_action)

        open_dir_action = QAction("打开配置与自定义目录", menu)
        open_dir_action.triggered.connect(self._open_data_dir)
        menu.addAction(open_dir_action)

        menu.addSeparator()

        quit_action = QAction("退出", menu)
        quit_action.triggered.connect(self._quit)
        menu.addAction(quit_action)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_activated)

    def show(self) -> None:
        self.tray.show()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._window.toggle_visibility()

    def _open_data_dir(self) -> None:
        data_dir = default_data_dir()
        data_dir.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir)))

    def _quit(self) -> None:
        self._window.save_geometry_to_config()
        self.tray.hide()
        self._app.quit()
