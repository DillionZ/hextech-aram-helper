from __future__ import annotations

HEXTECH_QSS = """
QWidget {
    background-color: #0B1324;
    color: #EFE6D5;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", sans-serif;
    font-size: 13px;
}

QWidget#OverlayRoot {
    background-color: #0B1324;
    border: 1px solid #C89B3C;
    border-radius: 10px;
}

QWidget#TitleBar {
    background-color: #081020;
    border-bottom: 1px solid #463714;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
}

QLabel {
    background-color: transparent;
    color: #EFE6D5;
}

QLabel#TitleLabel {
    color: #F0E6D2;
    font-size: 14px;
    font-weight: bold;
}

QLabel#StatusBadge {
    background-color: #131F36;
    border: 1px solid #2C3E5A;
    border-radius: 6px;
    padding: 5px 9px;
    color: #9BA6B8;
    font-size: 12px;
}

QLabel#SectionTitle {
    color: #D9B05B;
    font-size: 13px;
    font-weight: bold;
}

QLineEdit {
    background-color: #131F36;
    border: 1px solid #463714;
    border-radius: 6px;
    padding: 6px 10px;
    color: #F0E6D2;
    selection-background-color: #0AC8B9;
    selection-color: #081020;
}

QLineEdit:focus {
    border-color: #C89B3C;
    background-color: #172540;
}

QComboBox {
    background-color: #131F36;
    border: 1px solid #463714;
    border-radius: 6px;
    padding: 4px 10px;
    color: #F0E6D2;
    min-height: 22px;
}

QComboBox:hover {
    border-color: #C89B3C;
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QComboBox::down-arrow {
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #C8AA6E;
    margin-right: 6px;
}

QComboBox QAbstractItemView {
    background-color: #111D33;
    border: 1px solid #C89B3C;
    color: #EFE6D5;
    selection-background-color: #1E3A5F;
    selection-color: #0AC8B9;
    outline: 0px;
}

QCheckBox {
    background-color: transparent;
    color: #D8CEBC;
    spacing: 6px;
}

QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border-radius: 3px;
    border: 1px solid #C89B3C;
    background-color: #131F36;
}

QCheckBox::indicator:checked {
    background-color: #0AC8B9;
    border-color: #0AC8B9;
}

QPushButton {
    background-color: #16233B;
    border: 1px solid #8A6B2B;
    border-radius: 6px;
    color: #F0E6D2;
    padding: 5px 10px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #1F3050;
    border-color: #D9B05B;
}

QPushButton:pressed {
    background-color: #0E192C;
}

QPushButton#PrimaryBtn {
    background-color: #0A3A44;
    border: 1px solid #0AC8B9;
    color: #CDFAFA;
}

QPushButton#PrimaryBtn:hover {
    background-color: #0E4E5C;
}

QPushButton#CloseBtn {
    background-color: transparent;
    border: none;
    color: #9BA6B8;
    font-size: 16px;
    padding: 2px 8px;
}

QPushButton#CloseBtn:hover {
    color: #F0E6D2;
    background-color: #1A2842;
    border-radius: 4px;
}

QSlider::groove:horizontal {
    height: 4px;
    background: #23334F;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #C89B3C;
    border: 1px solid #F0E6D2;
    width: 12px;
    height: 12px;
    margin: -4px 0;
    border-radius: 6px;
}

QFrame#CardFrame {
    background-color: #111D33;
    border: 1px solid #263959;
    border-radius: 8px;
}

QFrame#CardRecommended {
    background-color: #102B3A;
    border: 2px solid #0AC8B9;
    border-radius: 8px;
}

QScrollArea {
    border: none;
    background-color: #0B1324;
}

QWidget#ScrollContent {
    background-color: #0B1324;
}

QScrollBar:vertical {
    background: #0B1324;
    width: 6px;
    margin: 2px 0;
}

QScrollBar::handle:vertical {
    background: #33486B;
    min-height: 28px;
    border-radius: 3px;
}

QScrollBar::handle:vertical:hover {
    background: #C89B3C;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    height: 0px;
    background: transparent;
}

QScrollBar:horizontal {
    background: #0B1324;
    height: 6px;
    margin: 2px 0 0 0;
}

QScrollBar::handle:horizontal {
    background: #33486B;
    min-width: 28px;
    border-radius: 3px;
}

QScrollBar::handle:horizontal:hover {
    background: #C89B3C;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    width: 0px;
    background: transparent;
}

QSizeGrip {
    background-color: transparent;
    width: 14px;
    height: 14px;
}
"""
