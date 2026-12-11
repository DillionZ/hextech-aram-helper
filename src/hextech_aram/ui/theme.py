from __future__ import annotations

HEXTECH_QSS = """
QWidget#OverlayRoot {
    background-color: #0A1428;
    border: 1px solid #C89B3C;
    border-radius: 10px;
    color: #F0E6D2;
    font-family: "Microsoft YaHei", "PingFang SC", sans-serif;
    font-size: 13px;
}

QWidget#TitleBar {
    background-color: #091428;
    border-bottom: 1px solid #463714;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
}

QLabel#TitleLabel {
    color: #C8AA6E;
    font-size: 14px;
    font-weight: bold;
}

QLabel#StatusBadge {
    background-color: #1E282D;
    border: 1px solid #3C3C41;
    border-radius: 4px;
    padding: 3px 8px;
    color: #A09B8C;
    font-size: 11px;
}

QLabel#SectionTitle {
    color: #C8AA6E;
    font-size: 13px;
    font-weight: bold;
    padding-top: 4px;
}

QLineEdit {
    background-color: #1E2328;
    border: 1px solid #463714;
    border-radius: 6px;
    padding: 6px 10px;
    color: #F0E6D2;
}

QLineEdit:focus {
    border-color: #C89B3C;
}

QPushButton {
    background-color: #1E2328;
    border: 1px solid #C89B3C;
    border-radius: 6px;
    color: #F0E6D2;
    padding: 5px 10px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #2A3138;
    border-color: #F0E6D2;
}

QPushButton#PrimaryBtn {
    background-color: #0A323C;
    border: 1px solid #0AC8B9;
    color: #CDFAFA;
}

QPushButton#PrimaryBtn:hover {
    background-color: #0E4654;
}

QPushButton#CloseBtn {
    background-color: transparent;
    border: none;
    color: #A09B8C;
    font-size: 15px;
    padding: 2px 6px;
}

QPushButton#CloseBtn:hover {
    color: #F0E6D2;
}

QFrame#CardFrame {
    background-color: #111D30;
    border: 1px solid #2A3A52;
    border-radius: 8px;
}

QFrame#CardRecommended {
    background-color: #122A38;
    border: 2px solid #0AC8B9;
    border-radius: 8px;
}

QScrollArea {
    border: none;
    background: transparent;
}
"""
