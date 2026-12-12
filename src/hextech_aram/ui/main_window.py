from __future__ import annotations

import ctypes
import html
import logging
import sys
from pathlib import Path
from typing import Sequence

from PySide6.QtCore import QPoint, Qt, QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizeGrip,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from hextech_aram import __version__
from hextech_aram.config import AppConfig, default_data_dir
from hextech_aram.data.repository import DataRepository
from hextech_aram.data.sync import sync_official_data
from hextech_aram.data.tencent_101 import fetch_and_cache_hero_detail
from hextech_aram.engine.build_advisor import (
    count_completed_legendaries,
    infer_playstyle,
    resolve_effective_build,
)
from hextech_aram.engine.matchup_advisor import analyze_matchup, score_playstyles_for_matchup
from hextech_aram.engine.recommender import recommend_stat_anvils, recommend_three_cards
from hextech_aram.models import (
    AugmentMatch,
    ChampionGuide,
    LcuState,
    LivePlayerInfo,
    MatchupAdvice,
    PlaystyleDecision,
)
from hextech_aram.ocr.matcher import match_three_cards
from hextech_aram.ocr.recognizer import AugmentOcrEngine
from hextech_aram.ui.theme import HEXTECH_QSS

logger = logging.getLogger(__name__)


class _SyncWorker(QThread):
    finished_ok = Signal(dict)
    failed = Signal(str)

    def __init__(self, remote_data_base_url: str = "") -> None:
        super().__init__()
        self._remote_url = remote_data_base_url

    def run(self) -> None:
        try:
            meta = sync_official_data(remote_data_base_url=self._remote_url)
            self.finished_ok.emit(meta)
        except Exception as exc:
            self.failed.emit(str(exc))


class _Hero101Worker(QThread):
    finished_hero = Signal(str)

    def __init__(
        self,
        champion_key: str,
        repo: DataRepository,
    ) -> None:
        super().__init__()
        self._champion_key = champion_key
        self._repo = repo

    def run(self) -> None:
        try:
            detail = fetch_and_cache_hero_detail(
                champion_key=self._champion_key,
                cache_dir=self._repo.cache_dir,
                items_by_id=self._repo.items_name_map(),
                augments_by_id=self._repo.augments_name_map(),
            )
            if detail:
                self.finished_hero.emit(self._champion_key)
        except Exception:
            pass


class _OcrWorker(QThread):
    finished_matches = Signal(list)
    failed = Signal(str)

    def __init__(
        self,
        engine: AugmentOcrEngine,
        scan_band: Sequence[float],
        repo: DataRepository,
        debug_dir: Path | None = None,
    ) -> None:
        super().__init__()
        self._engine = engine
        self._scan_band = scan_band
        self._repo = repo
        self._debug_dir = debug_dir

    def run(self) -> None:
        try:
            matches = self._engine.scan_screen_cards(
                self._scan_band,
                self._repo.augments,
                debug_dir=self._debug_dir,
            )
            self.finished_matches.emit(matches)
        except Exception as exc:
            self.failed.emit(str(exc))


class _HorizontalScrollArea(QScrollArea):
    """QScrollArea that converts vertical mouse-wheel scrolling into horizontal scrolling."""

    def wheelEvent(self, event) -> None:  # type: ignore[override]
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta != 0:
            bar = self.horizontalScrollBar()
            bar.setValue(bar.value() - delta)
            event.accept()
            return
        super().wheelEvent(event)


class OverlayWindow(QWidget):
    """Frameless, always-on-top Hextech ARAM assistant window."""

    lcu_state_signal = Signal(object)
    auto_ocr_signal = Signal(list)
    toggle_requested = Signal()
    ocr_requested = Signal()

    def __init__(self, config: AppConfig, repo: DataRepository) -> None:
        super().__init__()
        self.config = config
        self.repo = repo
        self.ocr_engine = AugmentOcrEngine()
        self._drag_pos: QPoint | None = None

        self._current_guide: ChampionGuide = self.repo.get_guide("Lux")
        self._chosen_augments: list[str] = []
        self._purchased_items: list[str] = []
        self._enemies: list[LivePlayerInfo] = []
        self._allies: list[LivePlayerInfo] = []
        self._ability_haste: float = 0.0
        self._round_index: int = 1
        self._manual_playstyle: str | None = None
        self._locked_override: str | None = None
        self._last_raw_matches: list[AugmentMatch] = []
        self._rerolled_flags: list[bool] = [False, False, False]
        self._active_decision: PlaystyleDecision | None = None

        self._sync_worker: _SyncWorker | None = None
        self._ocr_worker: _OcrWorker | None = None
        self._hero_worker: _Hero101Worker | None = None
        self._pending_hero_key: str | None = None
        self._last_lcu_phase: str = ""
        self._on_auto_ocr_toggled = None
        self._capture_excluded = False

        self.setObjectName("OverlayRoot")
        self.setWindowTitle(f"海克斯助手 v{__version__}")
        self.setMinimumSize(440, 560)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setStyleSheet(HEXTECH_QSS)
        self.setGeometry(
            self.config.window_x,
            self.config.window_y,
            max(460, self.config.window_width),
            max(640, self.config.window_height),
        )
        self.setWindowOpacity(self.config.opacity)

        self._build_ui()
        self._refresh_playstyle_combo()
        self._recompute_and_render()

        self.lcu_state_signal.connect(self._on_lcu_state)
        self.auto_ocr_signal.connect(self._on_auto_ocr_matches)
        self.toggle_requested.connect(self.toggle_visibility)
        self.ocr_requested.connect(self.trigger_ocr_scan)

        if not self.repo.has_global_101_cache():
            self.trigger_data_sync()
        self._trigger_hero_101_fetch(self._current_guide.champion_key)

    def bind_auto_ocr_toggle(self, callback) -> None:
        self._on_auto_ocr_toggled = callback

    def set_header_icon(self, icon) -> None:
        self.setWindowIcon(icon)
        pix = icon.pixmap(18, 18)
        if not pix.isNull():
            self.title_icon_label.setPixmap(pix)
            self.title_icon_label.setVisible(True)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)

        # Title bar
        title_bar = QWidget()
        title_bar.setObjectName("TitleBar")
        title_bar.setFixedHeight(42)
        tb_layout = QHBoxLayout(title_bar)
        tb_layout.setContentsMargins(12, 4, 8, 4)
        tb_layout.setSpacing(8)

        self.title_icon_label = QLabel()
        self.title_icon_label.setFixedSize(18, 18)
        self.title_icon_label.setVisible(False)
        tb_layout.addWidget(self.title_icon_label)

        title_label = QLabel(f"海克斯助手 v{__version__}")
        title_label.setObjectName("TitleLabel")
        tb_layout.addWidget(title_label)
        tb_layout.addStretch(1)

        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(40, 100)
        self.opacity_slider.setValue(int(self.config.opacity * 100))
        self.opacity_slider.setFixedWidth(72)
        self.opacity_slider.setToolTip("调节悬浮窗透明度")
        self.opacity_slider.valueChanged.connect(self._on_opacity_changed)
        tb_layout.addWidget(self.opacity_slider)

        hide_btn = QPushButton("—")
        hide_btn.setObjectName("CloseBtn")
        hide_btn.setToolTip("隐藏到托盘（单按 Alt 可呼出）")
        hide_btn.clicked.connect(self.hide)
        tb_layout.addWidget(hide_btn)

        root.addWidget(title_bar)

        # Body
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(12, 10, 12, 8)
        body_layout.setSpacing(8)

        # Status & sync row
        status_row = QHBoxLayout()
        status_row.setSpacing(8)
        self.status_badge = QLabel("LCU: 等待检测英雄联盟客户端")
        self.status_badge.setObjectName("StatusBadge")
        status_row.addWidget(self.status_badge, 1)

        self.sync_btn = QPushButton("同步版本数据")
        self.sync_btn.setFixedWidth(104)
        self.sync_btn.clicked.connect(self.trigger_data_sync)
        status_row.addWidget(self.sync_btn)
        body_layout.addLayout(status_row)

        # Search row
        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜英雄 / 外号（如：卡莎、EZ、火男、女警）")
        self.search_input.returnPressed.connect(self._on_search_submitted)
        search_row.addWidget(self.search_input, 1)

        search_btn = QPushButton("切换")
        search_btn.setFixedWidth(64)
        search_btn.clicked.connect(self._on_search_submitted)
        search_row.addWidget(search_btn)
        body_layout.addLayout(search_row)

        # Scrollable content
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("ScrollContent")
        self.content_layout = QVBoxLayout(content)
        self.content_layout.setContentsMargins(0, 0, 6, 0)
        self.content_layout.setSpacing(10)

        # 1. ChampSelect Bench Win-Rate Panel (horizontally scrollable for all bench champs)
        self.bench_card = QFrame()
        self.bench_card.setObjectName("CardFrame")
        bench_layout = QVBoxLayout(self.bench_card)
        bench_layout.setContentsMargins(10, 8, 10, 8)
        bench_layout.setSpacing(6)
        bench_title = QLabel("选人 / 候补席胜率排行（滚轮可左右滑动）")
        bench_title.setObjectName("SectionTitle")
        bench_layout.addWidget(bench_title)

        bench_scroll = _HorizontalScrollArea()
        bench_scroll.setWidgetResizable(True)
        bench_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        bench_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        bench_scroll.setFixedHeight(62)
        bench_scroll.setStyleSheet("background-color: transparent; border: none;")

        bench_inner = QWidget()
        bench_inner.setStyleSheet("background-color: transparent;")
        self.bench_buttons_row = QHBoxLayout(bench_inner)
        self.bench_buttons_row.setContentsMargins(0, 0, 0, 2)
        self.bench_buttons_row.setSpacing(6)
        bench_scroll.setWidget(bench_inner)

        bench_layout.addWidget(bench_scroll)
        self.bench_card.setVisible(False)
        self.content_layout.addWidget(self.bench_card)

        # 2. Match Context Bar (clean 3-row layout so nothing clips)
        ctx_card = QFrame()
        ctx_card.setObjectName("CardFrame")
        ctx_layout = QVBoxLayout(ctx_card)
        ctx_layout.setContentsMargins(10, 8, 10, 8)
        ctx_layout.setSpacing(6)

        ctx_row1 = QHBoxLayout()
        ctx_row1.setSpacing(6)
        self.playstyle_badge = QLabel("流派：暂定")
        self.playstyle_badge.setStyleSheet("color: #0AC8B9; font-weight: bold;")
        ctx_row1.addWidget(self.playstyle_badge, 1)

        self.round_combo = QComboBox()
        self.round_combo.setFixedWidth(92)
        for r in range(1, 5):
            self.round_combo.addItem(f"第 {r} 轮", r)
        self.round_combo.currentIndexChanged.connect(self._on_round_changed)
        ctx_row1.addWidget(self.round_combo)

        reset_btn = QPushButton("重置本局")
        reset_btn.setFixedWidth(76)
        reset_btn.clicked.connect(self._on_reset_match)
        ctx_row1.addWidget(reset_btn)
        ctx_layout.addLayout(ctx_row1)

        ctx_row2 = QHBoxLayout()
        ctx_row2.setSpacing(8)
        ps_lbl = QLabel("流派切换：")
        ps_lbl.setStyleSheet("color: #9BA6B8; font-size: 12px;")
        ctx_row2.addWidget(ps_lbl)
        self.playstyle_combo = QComboBox()
        self.playstyle_combo.currentIndexChanged.connect(self._on_manual_playstyle_changed)
        ctx_row2.addWidget(self.playstyle_combo, 1)
        ctx_layout.addLayout(ctx_row2)

        self.chosen_label = QLabel("已选海克斯 (0/4)：暂无")
        self.chosen_label.setWordWrap(True)
        self.chosen_label.setStyleSheet("color: #D9B05B; font-size: 12px;")
        ctx_layout.addWidget(self.chosen_label)

        self.content_layout.addWidget(ctx_card)

        # 3. Champion Guide Card
        self.guide_card = QFrame()
        self.guide_card.setObjectName("CardFrame")
        guide_layout = QVBoxLayout(self.guide_card)
        guide_layout.setContentsMargins(12, 10, 12, 10)
        guide_layout.setSpacing(7)

        self.champ_header = QLabel()
        self.champ_header.setObjectName("SectionTitle")
        self.champ_header.setWordWrap(True)
        guide_layout.addWidget(self.champ_header)

        self.special_banner = QLabel()
        self.special_banner.setWordWrap(True)
        self.special_banner.setStyleSheet(
            "background-color: #103242; border: 1px solid #0AC8B9; border-radius: 6px; padding: 6px 8px; color: #CDFAFA;"
        )
        self.special_banner.setVisible(False)
        guide_layout.addWidget(self.special_banner)

        self.matchup_banner = QLabel()
        self.matchup_banner.setWordWrap(True)
        self.matchup_banner.setStyleSheet(
            "background-color: #17243D; border: 1px solid #C89B3C; border-radius: 6px; padding: 6px 8px; color: #F0E6D2; font-size: 12px;"
        )
        self.matchup_banner.setVisible(False)
        guide_layout.addWidget(self.matchup_banner)

        self.build_label = QLabel()
        self.build_label.setTextFormat(Qt.TextFormat.RichText)
        self.build_label.setWordWrap(True)
        guide_layout.addWidget(self.build_label)

        self.aug_pref_label = QLabel()
        self.aug_pref_label.setTextFormat(Qt.TextFormat.RichText)
        self.aug_pref_label.setWordWrap(True)
        guide_layout.addWidget(self.aug_pref_label)

        self.tips_label = QLabel()
        self.tips_label.setTextFormat(Qt.TextFormat.RichText)
        self.tips_label.setWordWrap(True)
        guide_layout.addWidget(self.tips_label)

        self.content_layout.addWidget(self.guide_card)

        # 4. Hextech 3-choose-1 OCR section (2 clean rows, zero clipping)
        ocr_header_top = QHBoxLayout()
        ocr_title = QLabel("海克斯选卡推荐 (F8 · 支持3/4选1)")
        ocr_title.setObjectName("SectionTitle")
        ocr_header_top.addWidget(ocr_title, 1)

        self.auto_ocr_chk = QCheckBox("自动识别")
        self.auto_ocr_chk.setMinimumWidth(84)
        self.auto_ocr_chk.setChecked(self.config.auto_ocr_enabled)
        self.auto_ocr_chk.toggled.connect(self._on_auto_ocr_checked)
        ocr_header_top.addWidget(self.auto_ocr_chk)
        self.content_layout.addLayout(ocr_header_top)

        ocr_btn_row = QHBoxLayout()
        ocr_btn_row.setSpacing(8)

        self.ocr_btn = QPushButton("立即识别")
        self.ocr_btn.setObjectName("PrimaryBtn")
        self.ocr_btn.clicked.connect(self.trigger_ocr_scan)
        ocr_btn_row.addWidget(self.ocr_btn, 1)

        test_btn = QPushButton("模拟选卡")
        test_btn.clicked.connect(self._on_manual_ocr_test)
        ocr_btn_row.addWidget(test_btn, 1)

        anvil_btn = QPushButton("锻体碎片")
        anvil_btn.clicked.connect(self._on_stat_anvil_test)
        ocr_btn_row.addWidget(anvil_btn, 1)
        self.content_layout.addLayout(ocr_btn_row)

        self.ocr_cards_container = QVBoxLayout()
        self.ocr_cards_container.setSpacing(7)
        self.content_layout.addLayout(self.ocr_cards_container)
        self._render_ocr_placeholder("局内出现 3 张或 4 张海克斯强化卡时，将自动或按 F8 识别并标注「留 / 刷」。")

        self.content_layout.addStretch(1)
        scroll.setWidget(content)
        body_layout.addWidget(scroll, 1)

        # Footer with resize grip
        footer_row = QHBoxLayout()
        footer_row.setContentsMargins(0, 2, 0, 0)
        footer = QLabel("单按 Alt 隐藏/展开 · 游戏视频请设为「无边框」· 右下角可缩放")
        footer.setStyleSheet("color: #7E889B; font-size: 11px;")
        footer_row.addWidget(footer, 1)
        footer_row.addWidget(QSizeGrip(self))
        body_layout.addLayout(footer_row)

        root.addWidget(body, 1)

    def _on_opacity_changed(self, value: int) -> None:
        self.config.opacity = value / 100.0
        self.setWindowOpacity(self.config.opacity)

    def _on_auto_ocr_checked(self, checked: bool) -> None:
        self.config.auto_ocr_enabled = checked
        self.config.save()
        if self._on_auto_ocr_toggled is not None:
            self._on_auto_ocr_toggled(checked)

    def _on_search_submitted(self) -> None:
        query = self.search_input.text().strip()
        if not query:
            return
        champ = self.repo.find_champion(query)
        if champ:
            self._switch_champion(champ.id)
        else:
            self.status_badge.setText(f"未找到英雄: {query}")

    def _switch_champion(self, champion_key_or_id: str) -> None:
        guide = self.repo.get_guide(champion_key_or_id)
        if guide.champion_id != self._current_guide.champion_id:
            self._current_guide = guide
            self._manual_playstyle = None
            self._locked_override = None
            self._refresh_playstyle_combo()
            self._trigger_hero_101_fetch(guide.champion_key)
        elif not self._current_guide.hero_augment_tiers:
            self._trigger_hero_101_fetch(guide.champion_key)
        self._recompute_and_render()

    def _trigger_hero_101_fetch(self, champion_key: str) -> None:
        if not champion_key or not champion_key.isdigit():
            return
        if self._hero_worker and self._hero_worker.isRunning():
            self._pending_hero_key = champion_key
            return
        self._pending_hero_key = None
        self._hero_worker = _Hero101Worker(champion_key, self.repo)
        self._hero_worker.finished_hero.connect(self._on_hero_101_loaded)
        self._hero_worker.finished.connect(self._on_hero_worker_finished)
        self._hero_worker.start()

    def _on_hero_worker_finished(self) -> None:
        if self._pending_hero_key:
            next_key = self._pending_hero_key
            self._pending_hero_key = None
            self._trigger_hero_101_fetch(next_key)

    def _on_hero_101_loaded(self, champion_key: str) -> None:
        if self._current_guide.champion_key == champion_key:
            self._current_guide = self.repo.get_guide(champion_key)
            self._refresh_playstyle_combo()
            self._recompute_and_render()

    def _refresh_playstyle_combo(self) -> None:
        self.playstyle_combo.blockSignals(True)
        self.playstyle_combo.clear()
        self.playstyle_combo.addItem("自动判定流派", None)
        for b in self._current_guide.builds:
            self.playstyle_combo.addItem(b.playstyle, b.playstyle)
        self.playstyle_combo.blockSignals(False)

    def _on_manual_playstyle_changed(self) -> None:
        self._manual_playstyle = self.playstyle_combo.currentData()
        self._recompute_and_render()

    def _on_round_changed(self) -> None:
        val = self.round_combo.currentData()
        if isinstance(val, int):
            self._round_index = val
            self._recompute_and_render()

    def _on_reset_match(self) -> None:
        self._chosen_augments.clear()
        self._purchased_items.clear()
        self._enemies.clear()
        self._allies.clear()
        self._ability_haste = 0.0
        self._round_index = 1
        self._manual_playstyle = None
        self._locked_override = None
        self._last_raw_matches.clear()
        self._rerolled_flags = [False] * max(3, len(self._last_raw_matches))
        self.round_combo.setCurrentIndex(0)
        self._refresh_playstyle_combo()
        self._recompute_and_render()
        self._render_ocr_placeholder("已重置本局记录。")

    def _on_lcu_state(self, state: LcuState) -> None:
        if not state.connected:
            self.status_badge.setText(f"LCU: {state.phase}")
            self.bench_card.setVisible(False)
            self._last_lcu_phase = ""
            return

        # Automatically reset per-match state when entering a new ChampSelect
        if state.phase == "ChampSelect" and self._last_lcu_phase not in {"ChampSelect", ""}:
            self._chosen_augments.clear()
            self._purchased_items.clear()
            self._enemies.clear()
            self._allies.clear()
            self._ability_haste = 0.0
            self._round_index = 1
            self._manual_playstyle = None
            self._locked_override = None
            self._last_raw_matches.clear()
            self._rerolled_flags = [False] * max(3, len(self._last_raw_matches))
            self.round_combo.blockSignals(True)
            self.round_combo.setCurrentIndex(0)
            self.round_combo.blockSignals(False)

        self._last_lcu_phase = state.phase
        ah_text = f" · 急速 {int(state.ability_haste)}" if state.ability_haste > 0 else ""
        self.status_badge.setText(f"LCU 已连接 · 阶段: {state.phase}{ah_text}")

        if state.phase == "ChampSelect":
            self._render_bench(state.champion_key, state.bench_champion_keys)
        else:
            self.bench_card.setVisible(False)

        if state.phase in {"InProgress", "Reconnect"}:
            self._purchased_items = list(state.purchased_items)
            self._enemies = list(state.enemies)
            self._allies = list(state.allies)
            self._ability_haste = float(state.ability_haste)

        target = state.champion_key or state.champion_name
        if target:
            self._switch_champion(target)
        else:
            self._recompute_and_render()

    def _render_bench(self, current_key: str | None, bench_keys: Sequence[str]) -> None:
        while self.bench_buttons_row.count():
            item = self.bench_buttons_row.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        ranked = self.repo.rank_bench_champions(current_key, list(bench_keys))
        if not ranked:
            self.bench_card.setVisible(False)
            return
        self.bench_card.setVisible(True)
        for info in ranked:
            mark = "★" if info.is_current else ""
            btn = QPushButton(f"{mark}{info.name}\n{info.win_rate:.1f}% ({info.tier})")
            btn.setMinimumWidth(84)
            btn.setFixedHeight(44)
            btn.setStyleSheet(
                "border-color: #0AC8B9; color: #CDFAFA;" if info.is_current else ""
            )
            btn.clicked.connect(lambda _chk=False, cid=info.id: self._switch_champion(cid))
            self.bench_buttons_row.addWidget(btn)
        self.bench_buttons_row.addStretch(1)

    def _recompute_and_render(self) -> None:
        matchup_bonuses = score_playstyles_for_matchup(
            self._current_guide,
            self._enemies,
            self._allies,
            find_champion_fn=self.repo.find_champion,
        )
        aug_tags_map = {a.name: a.tags for a in self.repo.augments if a.tags}
        decision = infer_playstyle(
            self._current_guide,
            self._purchased_items,
            self._chosen_augments,
            manual_playstyle=self._manual_playstyle,
            matchup_bonuses=matchup_bonuses,
            augment_tags_by_name=aug_tags_map,
        )
        effective, new_lock = resolve_effective_build(
            self._current_guide,
            decision,
            self._purchased_items,
            self._chosen_augments,
            self.repo.get_synergies(),
            locked_override=self._locked_override,
            current_ability_haste=self._ability_haste,
        )
        self._locked_override = new_lock
        self._active_decision = effective
        matchup_advice = analyze_matchup(
            self._current_guide,
            effective.build,
            self._purchased_items,
            self._enemies,
            self._allies,
            find_champion_fn=self.repo.find_champion,
        )

        status_tag = "已判定" if effective.is_confirmed else "暂定"
        self.playstyle_badge.setText(
            f"流派：{effective.playstyle}（{status_tag} {int(effective.confidence * 100)}%）"
        )
        chosen_text = "、".join(self._chosen_augments) if self._chosen_augments else "暂无"
        self.chosen_label.setText(f"已选海克斯 ({len(self._chosen_augments)}/4)：{chosen_text}")

        self._render_guide(self._current_guide, effective, matchup_advice)

        if self._last_raw_matches:
            completed = count_completed_legendaries(self._purchased_items, self._current_guide.builds)
            ranked = recommend_three_cards(
                self._last_raw_matches,
                guide=self._current_guide,
                active_playstyle=effective,
                chosen_augments=self._chosen_augments,
                round_index=self._round_index,
                all_augments=self.repo.augments,
                synergies=self.repo.get_synergies(),
                completed_items_count=completed,
                rerolled_flags=self._rerolled_flags,
            )
            self._render_ocr_matches(ranked)

    def _render_guide(
        self,
        guide: ChampionGuide,
        decision: PlaystyleDecision,
        matchup: MatchupAdvice | None = None,
    ) -> None:
        fallback_note = "（通用模板）" if guide.is_fallback else ""
        date_note = f" · 国服 {guide.data_source_date}" if guide.data_source_date else ""
        spells = " + ".join(guide.summoner_spells)
        self.champ_header.setText(
            f"【{guide.champion_name}】胜率 {guide.win_rate:.1f}% · 召唤师技能：{spells}{date_note} {fallback_note}"
        )

        banners: list[str] = []
        if decision.cheese_title:
            banners.append(f"⚡ 骚套路激活：{decision.cheese_title} — {decision.cheese_desc}")
        if decision.override_reason:
            banners.append(f"🔄 {decision.override_reason}")
        if decision.haste_gap_note:
            banners.append(f"⏱ {decision.haste_gap_note}")

        if banners:
            self.special_banner.setText("\n".join(banners))
            self.special_banner.setVisible(True)
        else:
            self.special_banner.setVisible(False)

        m_lines: list[str] = []
        if matchup and matchup.enemy_summary:
            m_lines.append(matchup.enemy_summary)
        if decision.matchup_reason:
            m_lines.append(f"🎯 流派依据：{decision.matchup_reason}")
        if matchup and matchup.counter_notes:
            m_lines.append("🛡 针对建议：" + "；".join(matchup.counter_notes))
        if m_lines:
            self.matchup_banner.setText("\n".join(m_lines))
            self.matchup_banner.setVisible(True)
        else:
            self.matchup_banner.setVisible(False)

        b = decision.build
        esc = html.escape
        prereq_html = (
            f"<span style='color:#0AC8B9;font-weight:bold;'>先出前置：</span>"
            f"{esc(' → '.join(b.prerequisite_items))}<br/>"
            if b.prerequisite_items
            else ""
        )
        boots_text = matchup.recommended_boots if (matchup and matchup.recommended_boots) else b.boots
        boots_note = (
            f" <span style='color:#F0E6D2;'>({esc(matchup.boots_reason)})</span>"
            if matchup and matchup.boots_reason
            else ""
        )

        if matchup and matchup.ordered_steps:
            step_lines: list[str] = []
            for idx, st in enumerate(matchup.ordered_steps, start=1):
                if st.status == "已出":
                    color = "#6E7B91"
                    badge = "✓ 已出"
                elif st.status == "下一步":
                    color = "#0AC8B9"
                    badge = "👉 下一步"
                elif st.status == "针对装":
                    color = "#D9B05B"
                    badge = "⚡ 针对"
                else:
                    color = "#EFE6D5"
                    badge = st.status
                reason_str = f" <span style='color:#9BA6B8;'>({esc(st.reason)})</span>" if st.reason else ""
                step_lines.append(
                    f"&nbsp;&nbsp;{idx}. <span style='color:{color};font-weight:bold;'>[{badge}] {esc(st.item_name)}</span>{reason_str}"
                )
            items_html = (
                f"<span style='color:#0AC8B9;font-weight:bold;'>本局实时出装顺序：</span><br/>"
                + "<br/>".join(step_lines)
                + "<br/>"
            )
        else:
            core = esc(" → ".join(b.core_items))
            sit = esc(" / ".join(b.situational_items))
            items_html = (
                f"<span style='color:#0AC8B9;font-weight:bold;'>核心三件：</span>{core}<br/>"
                f"<span style='color:#9BA6B8;'>备选装备：{sit}</span>"
            )

        self.build_label.setText(
            f"<div style='line-height:1.55;color:#EFE6D5;'>"
            f"<span style='color:#D9B05B;font-weight:bold;'>当前流派：</span>"
            f"{esc(b.playstyle)} <span style='color:#9BA6B8;'>(参考胜率 {b.win_rate:.1f}%)</span><br/>"
            f"{prereq_html}"
            f"<span style='color:#D9B05B;font-weight:bold;'>鞋子：</span>{esc(boots_text)}{boots_note} &nbsp;|&nbsp; "
            f"<span style='color:#D9B05B;font-weight:bold;'>符文：</span>{esc(b.runes)}<br/>"
            f"{items_html}"
            f"</div>"
        )

        tags_str = esc("、".join(b.preferred_augment_tags or guide.preferred_augment_tags) or "通用")
        top_augs = esc("、".join(guide.top_augments) or "暂无")
        self.aug_pref_label.setText(
            f"<div style='line-height:1.5;color:#EFE6D5;'>"
            f"<span style='color:#D9B05B;font-weight:bold;'>优先海克斯标签：</span>{tags_str}<br/>"
            f"<span style='color:#0AC8B9;font-weight:bold;'>天花板强化：</span>{top_augs}"
            f"</div>"
        )

        tips = guide.tips if guide.tips else ["关注团战阵型与雪球开团时机。"]
        tips_html = "<br/>".join(f"• {esc(t)}" for t in tips)
        self.tips_label.setText(
            f"<div style='line-height:1.5;color:#CFD8E6;'>"
            f"<span style='color:#D9B05B;font-weight:bold;'>对局思路：</span><br/>{tips_html}"
            f"</div>"
        )

    def _render_ocr_placeholder(self, text: str) -> None:
        self._clear_layout(self.ocr_cards_container)
        box = QFrame()
        box.setObjectName("CardFrame")
        box_layout = QVBoxLayout(box)
        box_layout.setContentsMargins(10, 10, 10, 10)
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setStyleSheet("color: #9BA6B8;")
        box_layout.addWidget(lbl)
        self.ocr_cards_container.addWidget(box)

    def _render_ocr_matches(self, matches: list[AugmentMatch]) -> None:
        self._clear_layout(self.ocr_cards_container)
        for idx, match in enumerate(matches):
            card = QFrame()
            card.setObjectName("CardRecommended" if match.is_recommended else "CardFrame")
            layout = QVBoxLayout(card)
            layout.setContentsMargins(10, 8, 10, 8)
            layout.setSpacing(4)

            if match.augment is None:
                if match.raw_text:
                    msg = f"卡位 {idx + 1}：「{match.raw_text}」暂未收录（无评分数据）"
                else:
                    msg = f"卡位 {idx + 1}：未检测到卡片标题"
                title = QLabel(msg)
                title.setWordWrap(True)
                title.setStyleSheet("color: #9BA6B8;")
                layout.addWidget(title)
            else:
                aug = match.augment
                header_row = QHBoxLayout()
                rec_badge = "  ★ 首选" if match.is_recommended else ""
                advice_tag = f"[{match.reroll_advice}]"
                if match.reroll_advice == "刷":
                    advice_tag = f"[建议刷 · 更好概率 {int(match.better_prob * 100)}%]"

                hero_tier = self._current_guide.hero_augment_tiers.get(aug.name)
                tier_badge = (
                    f"官方 {hero_tier['tier']}"
                    if isinstance(hero_tier, dict) and hero_tier.get("tier")
                    else aug.tier
                )
                title = QLabel(
                    f"卡位 {idx + 1}：[{tier_badge}] {aug.name} · 胜率 {match.effective_win_rate:.1f}% · {advice_tag}{rec_badge}"
                )
                title.setWordWrap(True)
                if match.conflict_note:
                    title.setStyleSheet("color: #FF6B7B; font-weight: bold;")
                elif match.is_recommended:
                    title.setStyleSheet("color: #0AC8B9; font-weight: bold;")
                else:
                    title.setStyleSheet("color: #D9B05B; font-weight: bold;")
                header_row.addWidget(title, 1)

                pick_btn = QPushButton("选这张")
                pick_btn.setFixedWidth(68)
                pick_btn.clicked.connect(lambda _chk=False, name=aug.name: self._on_pick_augment(name))
                header_row.addWidget(pick_btn)
                layout.addLayout(header_row)

                notes: list[str] = []
                if match.conflict_note:
                    notes.append(f"⛔ {match.conflict_note}")
                if match.cheese_note:
                    notes.append(match.cheese_note)
                for cn in match.combo_notes:
                    notes.append(f"🔥 {cn}")
                notes.append(aug.tip or aug.description or "通用强化")

                desc = QLabel("\n".join(notes))
                desc.setWordWrap(True)
                desc.setStyleSheet("color: #D8E0EC;")
                layout.addWidget(desc)

            self.ocr_cards_container.addWidget(card)

    def _on_pick_augment(self, aug_name: str) -> None:
        if aug_name not in self._chosen_augments:
            self._chosen_augments.append(aug_name)
        if self._round_index < 4:
            self._round_index += 1
            self.round_combo.blockSignals(True)
            self.round_combo.setCurrentIndex(self._round_index - 1)
            self.round_combo.blockSignals(False)
        self._rerolled_flags = [False] * max(3, len(self._last_raw_matches))
        self._recompute_and_render()

    def trigger_ocr_scan(self) -> None:
        if self._ocr_worker and self._ocr_worker.isRunning():
            return
        self.ocr_btn.setEnabled(False)
        self.ocr_btn.setText("识别中...")
        self._ocr_worker = _OcrWorker(
            self.ocr_engine,
            self.config.ocr_scan_band,
            self.repo,
            debug_dir=default_data_dir() / "debug",
        )
        self._ocr_worker.finished_matches.connect(self._on_ocr_done)
        self._ocr_worker.failed.connect(self._on_ocr_failed)
        self._ocr_worker.start()

    def _on_ocr_done(self, matches: list[AugmentMatch]) -> None:
        self.ocr_btn.setEnabled(True)
        self.ocr_btn.setText("立即识别")
        self._last_raw_matches = matches
        self._rerolled_flags = [False] * len(matches)
        self._recompute_and_render()

    def _on_auto_ocr_matches(self, matches: list[AugmentMatch]) -> None:
        self._last_raw_matches = matches
        self._rerolled_flags = [False] * len(matches)
        self._recompute_and_render()

    def _on_ocr_failed(self, err: str) -> None:
        self.ocr_btn.setEnabled(True)
        self.ocr_btn.setText("立即识别")
        self._render_ocr_placeholder(f"识别失败：{err}")

    def _on_manual_ocr_test(self) -> None:
        text, ok = QInputDialog.getText(
            self,
            "模拟海克斯选卡（支持3/4选1）",
            "输入 3 或 4 个海克斯名称（用逗号分隔）：",
            text="尤里卡, 无限循环往复, 扳机炼狱, 大法师",
        )
        if not ok or not text.strip():
            return
        parts = [p.strip() for p in text.replace("，", ",").split(",") if p.strip()]
        if len(parts) >= 4:
            target_cards = parts[:4]
        else:
            while len(parts) < 3:
                parts.append("")
            target_cards = parts[:3]
        self._last_raw_matches = match_three_cards(target_cards, self.repo.augments)
        self._rerolled_flags = [False] * len(self._last_raw_matches)
        self._recompute_and_render()

    def _on_stat_anvil_test(self) -> None:
        text, ok = QInputDialog.getText(
            self,
            "锻体碎片推荐",
            "输入当前 3 个锻体碎片属性（用逗号分隔）：",
            text="攻击力, 法术强度, 技能急速",
        )
        if not ok or not text.strip():
            return
        opts = [p.strip() for p in text.replace("，", ",").split(",") if p.strip()]
        advices = recommend_stat_anvils(opts, self._active_decision, self._chosen_augments)
        lines = []
        for adv in advices:
            mark = "★ 优先留" if adv.is_recommended else "  备选"
            lines.append(f"{mark} [{adv.name}]（{int(adv.score)}分）— {adv.reason}")
        self._render_ocr_placeholder("锻体碎片推荐结果：\n" + "\n".join(lines))

    def trigger_data_sync(self) -> None:
        if self._sync_worker and self._sync_worker.isRunning():
            return
        self.sync_btn.setEnabled(False)
        self.sync_btn.setText("同步中...")
        self._sync_worker = _SyncWorker(self.config.remote_data_base_url)
        self._sync_worker.finished_ok.connect(self._on_sync_done)
        self._sync_worker.failed.connect(self._on_sync_failed)
        self._sync_worker.start()

    def _on_sync_done(self, meta: dict) -> None:
        self.sync_btn.setEnabled(True)
        self.sync_btn.setText("同步版本数据")
        self.repo.reload()
        self.config.last_synced_version = str(meta.get("version", ""))
        self.config.save()
        self.status_badge.setText(
            f"已同步 {meta.get('version')}（英雄 {meta.get('champion_count')} / 强化 {meta.get('augment_count')}）"
        )
        self._current_guide = self.repo.get_guide(self._current_guide.champion_id)
        self._refresh_playstyle_combo()
        if self._last_raw_matches:
            self._last_raw_matches = match_three_cards(
                [m.raw_text for m in self._last_raw_matches],
                self.repo.augments,
            )
        self._trigger_hero_101_fetch(self._current_guide.champion_key)
        self._recompute_and_render()

    def _on_sync_failed(self, err: str) -> None:
        self.sync_btn.setEnabled(True)
        self.sync_btn.setText("同步版本数据")
        self.status_badge.setText(f"同步失败: {err}")

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        if sys.platform == "win32" and not self._capture_excluded:
            self._capture_excluded = True
            try:
                user32 = ctypes.windll.user32
                user32.SetWindowDisplayAffinity.argtypes = [ctypes.c_void_p, ctypes.c_uint]
                user32.SetWindowDisplayAffinity.restype = ctypes.c_bool
                ok = user32.SetWindowDisplayAffinity(int(self.winId()), 0x11)
                if not ok:
                    logger.warning("SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE) returned False.")
            except Exception as exc:
                logger.warning("SetWindowDisplayAffinity failed: %s", exc)

    def toggle_visibility(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
            self.show()
            self.raise_()
            if sys.platform == "win32":
                try:
                    user32 = ctypes.windll.user32
                    user32.SetWindowPos.argtypes = [
                        ctypes.c_void_p,
                        ctypes.c_void_p,
                        ctypes.c_int,
                        ctypes.c_int,
                        ctypes.c_int,
                        ctypes.c_int,
                        ctypes.c_uint,
                    ]
                    user32.SetWindowPos.restype = ctypes.c_bool
                    # HWND_TOPMOST=-1, SWP_NOMOVE|SWP_NOSIZE|SWP_NOACTIVATE=0x0013
                    user32.SetWindowPos(int(self.winId()), -1, 0, 0, 0, 0, 0x0013)
                except Exception as exc:
                    logger.debug("SetWindowPos failed: %s", exc)

    def shutdown_workers(self) -> None:
        self._pending_hero_key = None
        for worker in (self._sync_worker, self._ocr_worker, self._hero_worker):
            if worker is not None and worker.isRunning():
                worker.wait(4000)

    def save_geometry_to_config(self) -> None:
        geo = self.geometry()
        self.config.window_x = geo.x()
        self.config.window_y = geo.y()
        self.config.window_width = geo.width()
        self.config.window_height = geo.height()
        self.config.save()

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    @staticmethod
    def _clear_layout(layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
