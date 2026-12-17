"""PySide6 desktop GUI for Typewriter Bot with Phosphor vector icons."""

from __future__ import annotations

from collections.abc import Callable
import threading
from typing import Any
from urllib.parse import urlparse

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .engine import TypewriterEngine
from .icons import ph_icon, ph_pixmap
from .models import LessonItem, LevelRule, LiveStats, SettingsStore, TypingSettings, parse_id_spec
from .theme import THEMES, ColorTokens, build_stylesheet, get_theme
from .widgets import (
    EmptyStateCard,
    LegalNoticeDialog,
    PresetBar,
    ProgressionGeneratorDialog,
    StatCard,
    StatusBadge,
    TypingPreset,
    ValidationBanner,
)

THEME_ORDER = ("dark", "light", "high_contrast")


class _UiBridge(QObject):
    log_signal = Signal(str)
    stats_signal = Signal(object)
    lessons_signal = Signal(object)
    action_done_signal = Signal()


class MainWindow(QMainWindow):
    """Main desktop window for configuring and running Typewriter Bot."""

    def __init__(
        self,
        store: SettingsStore | None = None,
        engine: TypewriterEngine | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle(f"Typewriter Bot {__version__} (edu.typewriter.at)")
        self.resize(940, 780)
        self.setMinimumSize(780, 660)

        self._bridge = _UiBridge()
        self._bridge.log_signal.connect(self._append_log)
        self._bridge.stats_signal.connect(self._render_stats)
        self._bridge.lessons_signal.connect(self._populate_lessons)
        self._bridge.action_done_signal.connect(self._on_async_action_done)

        self.store = store or SettingsStore()
        self.engine = engine or TypewriterEngine(
            settings_store=self.store,
            on_log=self._bridge.log_signal.emit,
            on_stats=self._bridge.stats_signal.emit,
        )
        self._scanned_lessons: list[LessonItem] = []
        self._syncing = False
        self._tokens = get_theme("dark")

        self._build_ui()
        self._register_shortcuts()

        initial = self.store.snapshot()
        self._load_settings_into_ui(initial)
        self.apply_theme(initial.theme)
        self._append_log("Ready. Click Open Browser (Ctrl+B) to sign in on edu.typewriter.at.")

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        root.addLayout(self._build_top_bar())
        root.addWidget(self._build_connection_box())

        self.tabs = QTabWidget()
        self.tabs.setIconSize(QSize(16, 16))
        self.tabs.setAccessibleName("Settings tabs")
        self.tabs.addTab(self._build_typing_tab(), "&1. Typing")
        self.tabs.addTab(self._build_lesson_tab(), "&2. Lessons")
        self.tabs.addTab(self._build_profiles_tab(), "&3. Speed Rules")
        root.addWidget(self.tabs, stretch=1)

        root.addWidget(self._build_status_box())
        root.addLayout(self._build_control_bar())
        root.addWidget(self._build_log_box())

    def _build_top_bar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setSpacing(10)

        self.brand_icon_lbl = QLabel()
        self.brand_icon_lbl.setFixedSize(24, 24)

        title = QLabel(f"Typewriter Bot  v{__version__}")
        title.setStyleSheet("font-size: 16px; font-weight: 700;")
        subtitle = QLabel("edu.typewriter.at")
        subtitle.setObjectName("mutedHint")

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title_col.addWidget(title)
        title_col.addWidget(subtitle)

        bar.addWidget(self.brand_icon_lbl)
        bar.addLayout(title_col)
        bar.addStretch(1)

        self.theme_icon_lbl = QLabel()
        self.theme_icon_lbl.setFixedSize(16, 16)

        theme_lbl = QLabel("&Theme:")
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Dark", "dark")
        self.theme_combo.addItem("Light", "light")
        self.theme_combo.addItem("High Contrast", "high_contrast")
        self.theme_combo.setAccessibleName("Color theme")
        self.theme_combo.setToolTip("Switch color theme (Ctrl+T)")
        self.theme_combo.currentIndexChanged.connect(self._on_theme_combo_changed)
        theme_lbl.setBuddy(self.theme_combo)

        self.help_btn = QPushButton("&Notes && Shortcuts")
        self.help_btn.setIconSize(QSize(15, 15))
        self.help_btn.setAccessibleName("Open shortcuts, local files, and legal notes")
        self.help_btn.clicked.connect(self._on_open_legal_dialog)

        bar.addWidget(self.theme_icon_lbl)
        bar.addWidget(theme_lbl)
        bar.addWidget(self.theme_combo)
        bar.addWidget(self.help_btn)
        return bar

    def _build_connection_box(self) -> QGroupBox:
        box = QGroupBox("Connection")
        grid = QGridLayout(box)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)

        url_lbl = QLabel("Site &URL:")
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://edu.typewriter.at")
        self.url_edit.setAccessibleName("Typewriter site URL")
        self.url_edit.editingFinished.connect(self._sync_ui_to_store)
        url_lbl.setBuddy(self.url_edit)

        browser_lbl = QLabel("B&rowser:")
        self.browser_combo = QComboBox()
        self.browser_combo.addItem("Chrome", "chrome")
        self.browser_combo.addItem("Edge", "edge")
        self.browser_combo.addItem("Firefox", "firefox")
        self.browser_combo.setAccessibleName("Browser")
        self.browser_combo.currentIndexChanged.connect(self._sync_ui_to_store)
        browser_lbl.setBuddy(self.browser_combo)

        self.persist_chk = QCheckBox("&Keep session")
        self.persist_chk.setToolTip("Save browser cookies locally between runs")
        self.persist_chk.setAccessibleName("Keep browser session cookies")
        self.persist_chk.toggled.connect(self._sync_ui_to_store)

        self.open_browser_btn = QPushButton("&Open Browser")
        self.open_browser_btn.setObjectName("primaryAccentBtn")
        self.open_browser_btn.setIconSize(QSize(16, 16))
        self.open_browser_btn.setToolTip("Open browser window (Ctrl+B)")
        self.open_browser_btn.clicked.connect(self._on_open_browser)

        self.overview_btn = QPushButton("O&verview")
        self.overview_btn.setIconSize(QSize(16, 16))
        self.overview_btn.setToolTip("Go to index.php?r=user/overview")
        self.overview_btn.clicked.connect(self._on_open_overview)

        grid.addWidget(url_lbl, 0, 0)
        grid.addWidget(self.url_edit, 0, 1)
        grid.addWidget(browser_lbl, 0, 2)
        grid.addWidget(self.browser_combo, 0, 3)
        grid.addWidget(self.persist_chk, 0, 4)
        grid.addWidget(self.open_browser_btn, 0, 5)
        grid.addWidget(self.overview_btn, 0, 6)

        login_lbl = QLabel("Lo&gin:")
        self.user_edit = QLineEdit()
        self.user_edit.setPlaceholderText("Username (optional; Bildungsportal sign-in works in the browser)")
        self.user_edit.setAccessibleName("Username")
        self.user_edit.editingFinished.connect(self._sync_ui_to_store)
        login_lbl.setBuddy(self.user_edit)

        pw_wrap = QHBoxLayout()
        pw_wrap.setSpacing(4)
        self.pass_edit = QLineEdit()
        self.pass_edit.setPlaceholderText("Password (not saved to disk)")
        self.pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.pass_edit.setAccessibleName("Password")

        self.toggle_pw_btn = QPushButton("Show")
        self.toggle_pw_btn.setCheckable(True)
        self.toggle_pw_btn.setIconSize(QSize(15, 15))
        self.toggle_pw_btn.setMinimumWidth(78)
        self.toggle_pw_btn.setAccessibleName("Show or hide password")
        self.toggle_pw_btn.toggled.connect(self._on_toggle_password_visibility)
        pw_wrap.addWidget(self.pass_edit, stretch=1)
        pw_wrap.addWidget(self.toggle_pw_btn)

        self.login_btn = QPushButton("&Fill Login")
        self.login_btn.setIconSize(QSize(16, 16))
        self.login_btn.setToolTip("Fill username and password on the open login form")
        self.login_btn.clicked.connect(self._on_fill_login)

        grid.addWidget(login_lbl, 1, 0)
        grid.addWidget(self.user_edit, 1, 1, 1, 2)
        grid.addLayout(pw_wrap, 1, 3, 1, 2)
        grid.addWidget(self.login_btn, 1, 5, 1, 2)
        return box

    def _build_typing_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        form.setContentsMargins(16, 14, 16, 14)
        form.setSpacing(12)

        self.preset_bar = PresetBar(on_select=self._apply_preset)
        form.addRow("Presets:", self.preset_bar)

        wpm_row = QHBoxLayout()
        self.wpm_slider = QSlider(Qt.Orientation.Horizontal)
        self.wpm_slider.setRange(10, 220)
        self.wpm_slider.setAccessibleName("Speed slider in words per minute")

        self.wpm_spin = QDoubleSpinBox()
        self.wpm_spin.setRange(5.0, 350.0)
        self.wpm_spin.setDecimals(1)
        self.wpm_spin.setSingleStep(2.5)
        self.wpm_spin.setSuffix(" WPM")
        self.wpm_spin.setAccessibleName("Speed in words per minute")

        self.cpm_label = QLabel("325 CPM (185 ms/key)")
        self.cpm_label.setObjectName("mutedHint")

        self.wpm_slider.valueChanged.connect(self._on_wpm_slider)
        self.wpm_spin.valueChanged.connect(self._on_wpm_spin)

        wpm_row.addWidget(self.wpm_slider, stretch=1)
        wpm_row.addWidget(self.wpm_spin)
        wpm_row.addWidget(self.cpm_label)
        form.addRow("Speed:", wpm_row)

        err_row = QHBoxLayout()
        self.err_slider = QSlider(Qt.Orientation.Horizontal)
        self.err_slider.setRange(0, 150)
        self.err_slider.setAccessibleName("Mistake rate slider")

        self.err_spin = QDoubleSpinBox()
        self.err_spin.setRange(0.0, 25.0)
        self.err_spin.setDecimals(1)
        self.err_spin.setSingleStep(0.2)
        self.err_spin.setSuffix(" %")
        self.err_spin.setAccessibleName("Mistake rate percentage")

        self.err_slider.valueChanged.connect(self._on_err_slider)
        self.err_spin.valueChanged.connect(self._on_err_spin)

        err_row.addWidget(self.err_slider, stretch=1)
        err_row.addWidget(self.err_spin)
        form.addRow("Mistake rate:", err_row)

        jit_row = QHBoxLayout()
        self.jitter_slider = QSlider(Qt.Orientation.Horizontal)
        self.jitter_slider.setRange(0, 50)
        self.jitter_slider.setAccessibleName("Timing variation slider")

        self.jitter_spin = QDoubleSpinBox()
        self.jitter_spin.setRange(0.0, 60.0)
        self.jitter_spin.setDecimals(0)
        self.jitter_spin.setSuffix(" %")
        self.jitter_spin.setAccessibleName("Timing variation percentage")

        self.jitter_slider.valueChanged.connect(lambda val: self.jitter_spin.setValue(float(val)))
        self.jitter_spin.valueChanged.connect(self._on_jitter_spin)

        jit_row.addWidget(self.jitter_slider, stretch=1)
        jit_row.addWidget(self.jitter_spin)
        form.addRow("Timing variation:", jit_row)

        sub_row = QHBoxLayout()
        self.reaction_spin = QSpinBox()
        self.reaction_spin.setRange(40, 1200)
        self.reaction_spin.setSingleStep(20)
        self.reaction_spin.setSuffix(" ms")
        self.reaction_spin.setAccessibleName("Pause after a mistake in milliseconds")
        self.reaction_spin.valueChanged.connect(self._sync_ui_to_store)

        self.layout_combo = QComboBox()
        self.layout_combo.addItem("QWERTZ (DE / AT)", "qwertz")
        self.layout_combo.addItem("QWERTY (EN / US)", "qwerty")
        self.layout_combo.setAccessibleName("Keyboard layout")
        self.layout_combo.currentIndexChanged.connect(self._sync_ui_to_store)

        self.correction_combo = QComboBox()
        self.correction_combo.addItem("Auto (Typewriter default)", "auto")
        self.correction_combo.addItem("Retype key only", "retype_only")
        self.correction_combo.addItem("Backspace first", "backspace")
        self.correction_combo.setAccessibleName("Mistake handling")
        self.correction_combo.currentIndexChanged.connect(self._sync_ui_to_store)

        sub_row.addWidget(QLabel("Pause before fix:"))
        sub_row.addWidget(self.reaction_spin)
        sub_row.addSpacing(10)
        sub_row.addWidget(QLabel("Keyboard:"))
        sub_row.addWidget(self.layout_combo)
        sub_row.addSpacing(10)
        sub_row.addWidget(QLabel("After mistake:"))
        sub_row.addWidget(self.correction_combo)
        form.addRow("Mistake options:", sub_row)

        adv_row = QHBoxLayout()
        self.advance_spin = QDoubleSpinBox()
        self.advance_spin.setRange(0.3, 30.0)
        self.advance_spin.setDecimals(1)
        self.advance_spin.setSingleStep(0.5)
        self.advance_spin.setSuffix(" s")
        self.advance_spin.setAccessibleName("Wait time between lessons")
        self.advance_spin.valueChanged.connect(self._sync_ui_to_store)

        self.enter_start_chk = QCheckBox("Press Enter if a start popup blocks the lesson")
        self.enter_start_chk.setAccessibleName("Press Enter if a start popup blocks the lesson")
        self.enter_start_chk.toggled.connect(self._sync_ui_to_store)

        adv_row.addWidget(self.advance_spin)
        adv_row.addSpacing(14)
        adv_row.addWidget(self.enter_start_chk, stretch=1)
        form.addRow("Next-lesson wait:", adv_row)

        hint = QLabel("Moving the sliders while a lesson is running updates the speed right away.")
        hint.setObjectName("mutedHint")
        form.addRow("", hint)
        return page

    def _build_lesson_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        top_row = QHBoxLayout()
        mode_lbl = QLabel("&Run mode:")
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Next unfinished lesson (Overview Cockpit)", "cockpit")
        self.mode_combo.addItem("Checked lessons from scanned list", "selected")
        self.mode_combo.addItem("Lesson IDs or range (startPractise&id=...)", "id_range")
        self.mode_combo.addItem("Currently open browser tab", "current_page")
        self.mode_combo.addItem("Direct lesson URL", "url")
        self.mode_combo.setAccessibleName("Lesson selection mode")
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        mode_lbl.setBuddy(self.mode_combo)

        top_row.addWidget(mode_lbl)
        top_row.addWidget(self.mode_combo, stretch=1)
        layout.addLayout(top_row)

        self.mode_stack = QStackedWidget()

        # Page 0: Cockpit
        p_cockpit = QWidget()
        l_cockpit = QVBoxLayout(p_cockpit)
        row_c = QHBoxLayout()
        row_c.addWidget(QLabel("How many lessons to run in a row:"))
        self.lesson_count_spin = QSpinBox()
        self.lesson_count_spin.setRange(1, 300)
        self.lesson_count_spin.setAccessibleName("Number of lessons to run in a row")
        self.lesson_count_spin.valueChanged.connect(self._sync_ui_to_store)
        row_c.addWidget(self.lesson_count_spin)
        row_c.addStretch(1)
        l_cockpit.addLayout(row_c)
        cockpit_hint = QLabel(
            "Opens your overview page, clicks the main start button, and moves on until the count finishes."
        )
        cockpit_hint.setObjectName("mutedHint")
        l_cockpit.addWidget(cockpit_hint)
        l_cockpit.addStretch(1)
        self.mode_stack.addWidget(p_cockpit)

        # Page 1: Scanned lessons
        p_scan = QWidget()
        l_scan = QVBoxLayout(p_scan)
        l_scan.setContentsMargins(0, 0, 0, 0)
        l_scan.setSpacing(8)

        scan_btns = QHBoxLayout()
        self.scan_cur_btn = QPushButton("Scan Page")
        self.scan_cur_btn.setIconSize(QSize(15, 15))
        self.scan_cur_btn.setToolTip("Scan the open browser tab for lessons (Ctrl+L)")
        self.scan_cur_btn.clicked.connect(lambda: self._on_scan_lessons(False))

        self.scan_ov_btn = QPushButton("Overview && Scan")
        self.scan_ov_btn.setIconSize(QSize(15, 15))
        self.scan_ov_btn.clicked.connect(lambda: self._on_scan_lessons(True))

        self.sel_all_btn = QPushButton("All")
        self.sel_all_btn.setIconSize(QSize(15, 15))
        self.sel_all_btn.clicked.connect(
            lambda: self._set_all_lesson_checks(only_unfinished=False, checked=True)
        )

        self.sel_open_btn = QPushButton("Unfinished")
        self.sel_open_btn.setIconSize(QSize(15, 15))
        self.sel_open_btn.clicked.connect(
            lambda: self._set_all_lesson_checks(only_unfinished=True, checked=True)
        )

        self.sel_clear_btn = QPushButton("None")
        self.sel_clear_btn.setIconSize(QSize(15, 15))
        self.sel_clear_btn.clicked.connect(
            lambda: self._set_all_lesson_checks(only_unfinished=False, checked=False)
        )

        self.lesson_filter_edit = QLineEdit()
        self.lesson_filter_edit.setPlaceholderText("Filter by number or title...")
        self.lesson_filter_edit.setClearButtonEnabled(True)
        self.lesson_filter_edit.setAccessibleName("Filter scanned lessons")
        self.lesson_filter_edit.textChanged.connect(self._filter_lesson_list)

        scan_btns.addWidget(self.scan_cur_btn)
        scan_btns.addWidget(self.scan_ov_btn)
        scan_btns.addWidget(self.sel_all_btn)
        scan_btns.addWidget(self.sel_open_btn)
        scan_btns.addWidget(self.sel_clear_btn)
        scan_btns.addWidget(self.lesson_filter_edit, stretch=1)
        l_scan.addLayout(scan_btns)

        self.scan_content_stack = QStackedWidget()
        self.empty_lessons_card = EmptyStateCard(
            on_scan_overview=lambda: self._on_scan_lessons(True),
            on_scan_current=lambda: self._on_scan_lessons(False),
        )
        self.lesson_list = QListWidget()
        self.lesson_list.setAccessibleName("Scanned lessons list")
        self.lesson_list.itemChanged.connect(self._on_lesson_check_changed)

        self.scan_content_stack.addWidget(self.empty_lessons_card)
        self.scan_content_stack.addWidget(self.lesson_list)
        l_scan.addWidget(self.scan_content_stack, stretch=1)

        self.scan_summary_lbl = QLabel("0 lessons scanned")
        self.scan_summary_lbl.setObjectName("mutedHint")
        l_scan.addWidget(self.scan_summary_lbl)
        self.mode_stack.addWidget(p_scan)

        # Page 2: Lesson IDs / Ranges
        p_ids = QWidget()
        l_ids = QVBoxLayout(p_ids)
        id_row = QHBoxLayout()
        id_row.addWidget(QLabel("Lesson IDs:"))
        self.id_spec_edit = QLineEdit()
        self.id_spec_edit.setPlaceholderText("500-505, 510, 512")
        self.id_spec_edit.setAccessibleName("Lesson IDs and ranges")
        self.id_spec_edit.textChanged.connect(self._on_id_spec_changed)
        id_row.addWidget(self.id_spec_edit, stretch=1)
        l_ids.addLayout(id_row)

        self.id_validation_banner = ValidationBanner()
        l_ids.addWidget(self.id_validation_banner)
        l_ids.addStretch(1)
        self.mode_stack.addWidget(p_ids)

        # Page 3: Current open tab
        p_cur = QWidget()
        l_cur = QVBoxLayout(p_cur)
        self._cur_page_banner = ValidationBanner()
        self._cur_page_banner.set_feedback(
            "info",
            "Open any exercise in the browser window first, then click Start (F5).",
        )
        l_cur.addWidget(self._cur_page_banner)
        l_cur.addStretch(1)
        self.mode_stack.addWidget(p_cur)

        # Page 4: Direct URL
        p_url = QWidget()
        l_url = QVBoxLayout(p_url)
        url_row = QHBoxLayout()
        url_row.addWidget(QLabel("Lesson URL:"))
        self.custom_url_edit = QLineEdit()
        self.custom_url_edit.setPlaceholderText(
            "https://edu.typewriter.at/index.php?r=typewriter/startPractise&id=500"
        )
        self.custom_url_edit.setAccessibleName("Direct lesson URL")
        self.custom_url_edit.textChanged.connect(self._on_custom_url_changed)
        url_row.addWidget(self.custom_url_edit, stretch=1)
        l_url.addLayout(url_row)

        self.url_validation_banner = ValidationBanner()
        l_url.addWidget(self.url_validation_banner)
        l_url.addStretch(1)
        self.mode_stack.addWidget(p_url)

        layout.addWidget(self.mode_stack, stretch=1)
        return page

    def _build_profiles_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        header_row = QHBoxLayout()
        desc = QLabel(
            "Use different speeds or mistake rates on specific lesson numbers, or fill a gradual ramp."
        )
        desc.setObjectName("mutedHint")
        self.gen_ramp_btn = QPushButton("Fill Ramp...")
        self.gen_ramp_btn.setObjectName("primaryAccentBtn")
        self.gen_ramp_btn.setIconSize(QSize(15, 15))
        self.gen_ramp_btn.clicked.connect(self._on_open_progression_wizard)

        self.clear_rules_btn = QPushButton("Clear All")
        self.clear_rules_btn.setIconSize(QSize(15, 15))
        self.clear_rules_btn.clicked.connect(self._on_clear_rules)

        header_row.addWidget(desc, stretch=1)
        header_row.addWidget(self.gen_ramp_btn)
        header_row.addWidget(self.clear_rules_btn)
        layout.addLayout(header_row)

        add_bar = QHBoxLayout()
        self.rule_start_spin = QSpinBox()
        self.rule_start_spin.setRange(1, 9999)
        self.rule_start_spin.setValue(1)
        self.rule_start_spin.setAccessibleName("Start lesson number")

        self.rule_end_spin = QSpinBox()
        self.rule_end_spin.setRange(1, 9999)
        self.rule_end_spin.setValue(10)
        self.rule_end_spin.setAccessibleName("End lesson number")

        self.rule_wpm_spin = QDoubleSpinBox()
        self.rule_wpm_spin.setRange(5.0, 350.0)
        self.rule_wpm_spin.setValue(55.0)
        self.rule_wpm_spin.setSuffix(" WPM")
        self.rule_wpm_spin.setAccessibleName("Rule speed in WPM")

        self.rule_err_spin = QDoubleSpinBox()
        self.rule_err_spin.setRange(0.0, 25.0)
        self.rule_err_spin.setDecimals(1)
        self.rule_err_spin.setValue(2.0)
        self.rule_err_spin.setSuffix(" %")
        self.rule_err_spin.setAccessibleName("Rule mistake rate")

        self.add_rule_btn = QPushButton("Add")
        self.add_rule_btn.setIconSize(QSize(15, 15))
        self.add_rule_btn.clicked.connect(self._on_add_rule)

        self.del_rule_btn = QPushButton("Remove")
        self.del_rule_btn.setIconSize(QSize(15, 15))
        self.del_rule_btn.clicked.connect(self._on_remove_rule)

        add_bar.addWidget(QLabel("From:"))
        add_bar.addWidget(self.rule_start_spin)
        add_bar.addWidget(QLabel("To:"))
        add_bar.addWidget(self.rule_end_spin)
        add_bar.addWidget(QLabel("Speed:"))
        add_bar.addWidget(self.rule_wpm_spin)
        add_bar.addWidget(QLabel("Mistakes:"))
        add_bar.addWidget(self.rule_err_spin)
        add_bar.addWidget(self.add_rule_btn)
        add_bar.addWidget(self.del_rule_btn)
        layout.addLayout(add_bar)

        self.rules_table = QTableWidget(0, 4)
        self.rules_table.setAccessibleName("Speed rules table")
        self.rules_table.setHorizontalHeaderLabels(
            ["From Lesson", "To Lesson", "Speed (WPM)", "Mistakes (%)"]
        )
        self.rules_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.rules_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self.rules_table, stretch=1)
        return page

    def _build_status_box(self) -> QGroupBox:
        box = QGroupBox("Status")
        v = QVBoxLayout(box)
        v.setSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(8)

        state_wrap = QVBoxLayout()
        state_cap = QLabel("State")
        state_cap.setObjectName("mutedHint")
        self.status_badge = StatusBadge()
        state_wrap.addWidget(state_cap)
        state_wrap.addWidget(self.status_badge)
        row.addLayout(state_wrap)

        self.card_lesson = StatCard("Lesson", "-", "ph.books")
        self.card_wpm = StatCard("Live Speed", "0.0 WPM", "ph.gauge")
        self.card_chars = StatCard("Typed", "0 / 0", "ph.keyboard")
        self.card_errors = StatCard("Mistakes", "0", "ph.warning-circle-fill")
        self.card_completed = StatCard("Finished", "0", "ph.check-circle-fill")

        for card in (
            self.card_lesson,
            self.card_wpm,
            self.card_chars,
            self.card_errors,
            self.card_completed,
        ):
            row.addWidget(card, stretch=1)

        v.addLayout(row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%p%")
        self.progress_bar.setAccessibleName("Lesson progress")
        v.addWidget(self.progress_bar)
        return box

    def _build_control_bar(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)

        self.start_btn = QPushButton("&Start  (F5)")
        self.start_btn.setObjectName("startBtn")
        self.start_btn.setIconSize(QSize(18, 18))
        self.start_btn.setToolTip("Start typing (F5 or Ctrl+Enter)")
        self.start_btn.clicked.connect(self._on_start)

        self.pause_btn = QPushButton("&Pause  (Ctrl+P)")
        self.pause_btn.setObjectName("pauseBtn")
        self.pause_btn.setIconSize(QSize(16, 16))
        self.pause_btn.setEnabled(False)
        self.pause_btn.setToolTip("Pause or resume (Ctrl+P)")
        self.pause_btn.clicked.connect(self._on_pause_resume)

        self.stop_btn = QPushButton("S&top  (Esc)")
        self.stop_btn.setObjectName("stopBtn")
        self.stop_btn.setIconSize(QSize(16, 16))
        self.stop_btn.setEnabled(False)
        self.stop_btn.setToolTip("Stop right away (Esc)")
        self.stop_btn.clicked.connect(self._on_stop)

        self.save_btn = QPushButton("Sa&ve")
        self.save_btn.setIconSize(QSize(16, 16))
        self.save_btn.setToolTip("Save settings (Ctrl+S)")
        self.save_btn.clicked.connect(self._on_save_settings)

        row.addWidget(self.start_btn, stretch=2)
        row.addWidget(self.pause_btn, stretch=1)
        row.addWidget(self.stop_btn, stretch=1)
        row.addWidget(self.save_btn, stretch=1)
        return row

    def _build_log_box(self) -> QGroupBox:
        box = QGroupBox("Log")
        v = QVBoxLayout(box)
        v.setSpacing(4)

        toolbar = QHBoxLayout()
        hint = QLabel("Recent events")
        hint.setObjectName("mutedHint")
        self.clear_log_btn = QPushButton("Clear")
        self.clear_log_btn.setIconSize(QSize(14, 14))
        self.clear_log_btn.setFixedWidth(92)
        self.clear_log_btn.setAccessibleName("Clear log")
        self.clear_log_btn.clicked.connect(lambda: self.log_view.clear())
        toolbar.addWidget(hint)
        toolbar.addStretch(1)
        toolbar.addWidget(self.clear_log_btn)
        v.addLayout(toolbar)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(500)
        self.log_view.setFixedHeight(105)
        self.log_view.setAccessibleName("Event log")
        v.addWidget(self.log_view)
        return box

    def _register_shortcuts(self) -> None:
        QShortcut(QKeySequence("F5"), self, activated=self._on_start)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self._on_start)
        QShortcut(QKeySequence("Ctrl+P"), self, activated=self._on_pause_resume)
        QShortcut(QKeySequence("Escape"), self, activated=self._on_stop)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._on_save_settings)
        QShortcut(QKeySequence("Ctrl+B"), self, activated=self._on_open_browser)
        QShortcut(QKeySequence("Ctrl+L"), self, activated=lambda: self._on_scan_lessons(False))
        QShortcut(QKeySequence("Ctrl+T"), self, activated=self.cycle_theme)

    # ------------------------------------------------------------------
    # Theme & Dynamic Vector Icon Tinting
    # ------------------------------------------------------------------

    def apply_theme(self, theme_name: str) -> None:
        tokens = get_theme(theme_name if theme_name in THEMES else "dark")
        self._tokens = tokens
        stylesheet = build_stylesheet(tokens)
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setStyleSheet(stylesheet)
        self.setStyleSheet(stylesheet)

        self._refresh_icons(tokens)
        self.status_badge.apply_tokens(tokens)
        self.preset_bar.apply_tokens(tokens)
        self.empty_lessons_card.apply_tokens(tokens)
        self.id_validation_banner.apply_tokens(tokens)
        self.url_validation_banner.apply_tokens(tokens)
        self._cur_page_banner.apply_tokens(tokens)
        for card in (
            self.card_lesson,
            self.card_wpm,
            self.card_chars,
            self.card_errors,
            self.card_completed,
        ):
            card.apply_tokens(tokens)

        self._syncing = True
        try:
            self._select_combo_data(self.theme_combo, tokens.name)
        finally:
            self._syncing = False
        self.store.update(theme=tokens.name)

    def _refresh_icons(self, t: ColorTokens) -> None:
        fg = t.text_primary
        on_acc = t.text_on_accent

        self.setWindowIcon(ph_icon("ph.keyboard", t.accent_primary))
        self.brand_icon_lbl.setPixmap(ph_pixmap("ph.keyboard", t.accent_primary, 22))
        self.theme_icon_lbl.setPixmap(ph_pixmap("ph.palette", t.text_secondary, 16))
        self.help_btn.setIcon(ph_icon("ph.info", fg))

        self.open_browser_btn.setIcon(ph_icon("ph.globe", on_acc))
        self.overview_btn.setIcon(ph_icon("ph.squares-four", fg))
        pw_icon = "ph.eye-slash" if self.toggle_pw_btn.isChecked() else "ph.eye"
        self.toggle_pw_btn.setIcon(ph_icon(pw_icon, fg))
        self.login_btn.setIcon(ph_icon("ph.sign-in", fg))

        self.tabs.setTabIcon(0, ph_icon("ph.sliders-horizontal", fg))
        self.tabs.setTabIcon(1, ph_icon("ph.books", fg))
        self.tabs.setTabIcon(2, ph_icon("ph.chart-line-up", fg))

        self.scan_cur_btn.setIcon(ph_icon("ph.magnifying-glass", fg))
        self.scan_ov_btn.setIcon(ph_icon("ph.arrows-clockwise", fg))
        self.sel_all_btn.setIcon(ph_icon("ph.check-square", fg))
        self.sel_open_btn.setIcon(ph_icon("ph.list-bullets", fg))
        self.sel_clear_btn.setIcon(ph_icon("ph.square", fg))

        self.gen_ramp_btn.setIcon(ph_icon("ph.magic-wand", on_acc))
        self.clear_rules_btn.setIcon(ph_icon("ph.eraser", fg))
        self.add_rule_btn.setIcon(ph_icon("ph.plus", fg))
        self.del_rule_btn.setIcon(ph_icon("ph.trash", fg))

        self.start_btn.setIcon(ph_icon("ph.play-fill", on_acc))
        pause_icon = "ph.play-fill" if self.engine.is_paused else "ph.pause-fill"
        self.pause_btn.setIcon(ph_icon(pause_icon, on_acc))
        self.stop_btn.setIcon(ph_icon("ph.stop-fill", on_acc))
        self.save_btn.setIcon(ph_icon("ph.floppy-disk", fg))
        self.clear_log_btn.setIcon(ph_icon("ph.eraser", fg))

    def cycle_theme(self) -> None:
        cur = str(self.theme_combo.currentData() or "dark")
        idx = THEME_ORDER.index(cur) if cur in THEME_ORDER else 0
        next_theme = THEME_ORDER[(idx + 1) % len(THEME_ORDER)]
        self.apply_theme(next_theme)

    def _on_theme_combo_changed(self) -> None:
        if not self._syncing:
            self.apply_theme(str(self.theme_combo.currentData() or "dark"))

    # ------------------------------------------------------------------
    # Synchronization between UI widgets and SettingsStore
    # ------------------------------------------------------------------

    def _load_settings_into_ui(self, s: TypingSettings) -> None:
        self._syncing = True
        try:
            self._select_combo_data(self.theme_combo, s.theme)
            self.url_edit.setText(s.base_url)
            self._select_combo_data(self.browser_combo, s.browser)
            self.persist_chk.setChecked(s.persist_profile)
            self.user_edit.setText(s.username)

            self.wpm_spin.setValue(s.wpm)
            self.wpm_slider.setValue(int(round(min(220.0, max(10.0, s.wpm)))))
            self._update_cpm_label(s.wpm)

            self.err_spin.setValue(s.error_rate)
            self.err_slider.setValue(int(round(min(150.0, max(0.0, s.error_rate * 10.0)))))

            self.jitter_spin.setValue(s.jitter_pct)
            self.jitter_slider.setValue(int(round(min(50.0, max(0.0, s.jitter_pct)))))

            self.reaction_spin.setValue(s.reaction_ms)
            self._select_combo_data(self.layout_combo, s.keyboard_layout)
            self._select_combo_data(self.correction_combo, s.correction_mode)
            self.advance_spin.setValue(s.auto_advance_delay)
            self.enter_start_chk.setChecked(s.press_enter_to_start)

            self._select_combo_data(self.mode_combo, s.lesson_mode)
            self.mode_stack.setCurrentIndex(max(0, self.mode_combo.currentIndex()))
            self.lesson_count_spin.setValue(s.lesson_count)
            self.id_spec_edit.setText(s.lesson_id_spec)
            self.custom_url_edit.setText(s.custom_url)

            self._render_rules_table(s.level_rules)
            self.preset_bar.sync_active(s.wpm, s.error_rate, s.jitter_pct)
        finally:
            self._syncing = False

        self._validate_id_spec(s.lesson_id_spec)
        self._validate_custom_url(s.custom_url)

    def _sync_ui_to_store(self) -> None:
        if self._syncing:
            return
        selected_urls = self._checked_lesson_urls()

        wpm = float(self.wpm_spin.value())
        err = float(self.err_spin.value())
        jit = float(self.jitter_spin.value())
        self.preset_bar.sync_active(wpm, err, jit)

        self.store.update(
            theme=str(self.theme_combo.currentData() or "dark"),
            base_url=self.url_edit.text().strip() or "https://edu.typewriter.at",
            browser=str(self.browser_combo.currentData()),
            persist_profile=self.persist_chk.isChecked(),
            username=self.user_edit.text().strip(),
            wpm=wpm,
            error_rate=err,
            jitter_pct=jit,
            reaction_ms=int(self.reaction_spin.value()),
            keyboard_layout=str(self.layout_combo.currentData()),
            correction_mode=str(self.correction_combo.currentData()),
            auto_advance_delay=float(self.advance_spin.value()),
            press_enter_to_start=self.enter_start_chk.isChecked(),
            lesson_mode=str(self.mode_combo.currentData()),
            lesson_count=int(self.lesson_count_spin.value()),
            selected_lesson_urls=selected_urls,
            lesson_id_spec=self.id_spec_edit.text().strip(),
            custom_url=self.custom_url_edit.text().strip(),
            level_rules=self._read_rules_from_table(),
        )

    def _checked_lesson_urls(self) -> list[str]:
        urls: list[str] = []
        for idx in range(self.lesson_list.count()):
            item = self.lesson_list.item(idx)
            if item.checkState() == Qt.CheckState.Checked:
                url = item.data(Qt.ItemDataRole.UserRole)
                if isinstance(url, str) and url:
                    urls.append(url)
        return urls

    @staticmethod
    def _select_combo_data(combo: QComboBox, value: Any) -> None:
        idx = combo.findData(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    # ------------------------------------------------------------------
    # Presets, Sliders, Validation & Speed Rules
    # ------------------------------------------------------------------

    def _apply_preset(self, preset: TypingPreset) -> None:
        self._syncing = True
        try:
            self.wpm_spin.setValue(preset.wpm)
            self.wpm_slider.setValue(int(round(preset.wpm)))
            self._update_cpm_label(preset.wpm)

            self.err_spin.setValue(preset.error_rate)
            self.err_slider.setValue(int(round(preset.error_rate * 10.0)))

            self.jitter_spin.setValue(preset.jitter_pct)
            self.jitter_slider.setValue(int(round(preset.jitter_pct)))

            self.reaction_spin.setValue(preset.reaction_ms)
        finally:
            self._syncing = False
        self._sync_ui_to_store()
        self._append_log(f"Preset loaded: {preset.label}")

    def _update_cpm_label(self, wpm: float) -> None:
        cpm = int(round(wpm * 5.0))
        ms_per_key = int(round(60000.0 / max(1, cpm)))
        self.cpm_label.setText(f"{cpm} CPM ({ms_per_key} ms/key)")

    def _on_toggle_password_visibility(self, visible: bool) -> None:
        self.pass_edit.setEchoMode(
            QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password
        )
        self.toggle_pw_btn.setText("Hide" if visible else "Show")
        pw_icon = "ph.eye-slash" if visible else "ph.eye"
        self.toggle_pw_btn.setIcon(ph_icon(pw_icon, self._tokens.text_primary))

    def _on_wpm_slider(self, value: int) -> None:
        if not self._syncing:
            self._syncing = True
            self.wpm_spin.setValue(float(value))
            self._syncing = False
            self._update_cpm_label(float(value))
            self._sync_ui_to_store()

    def _on_wpm_spin(self, value: float) -> None:
        self._update_cpm_label(value)
        if not self._syncing:
            self._syncing = True
            self.wpm_slider.setValue(int(round(min(220.0, max(10.0, value)))))
            self._syncing = False
            self._sync_ui_to_store()

    def _on_err_slider(self, value: int) -> None:
        if not self._syncing:
            self._syncing = True
            self.err_spin.setValue(value / 10.0)
            self._syncing = False
            self._sync_ui_to_store()

    def _on_err_spin(self, value: float) -> None:
        if not self._syncing:
            self._syncing = True
            self.err_slider.setValue(int(round(min(150.0, max(0.0, value * 10.0)))))
            self._syncing = False
            self._sync_ui_to_store()

    def _on_jitter_spin(self, value: float) -> None:
        if not self._syncing:
            self._syncing = True
            self.jitter_slider.setValue(int(round(min(50.0, max(0.0, value)))))
            self._syncing = False
            self._sync_ui_to_store()

    def _on_mode_changed(self, index: int) -> None:
        self.mode_stack.setCurrentIndex(max(0, index))
        self._sync_ui_to_store()

    def _on_id_spec_changed(self, text: str) -> None:
        self._validate_id_spec(text)
        self._sync_ui_to_store()

    def _validate_id_spec(self, text: str) -> None:
        cleaned = text.strip()
        if not cleaned:
            self.id_validation_banner.set_feedback(
                "info",
                "Type lesson IDs or ranges separated by commas, like 500-505, 510.",
            )
            return
        try:
            ids = parse_id_spec(cleaned)
        except ValueError as exc:
            self.id_validation_banner.set_feedback("error", str(exc))
            return
        preview = ", ".join(str(i) for i in ids[:8])
        extra = f" (+{len(ids) - 8} more)" if len(ids) > 8 else ""
        self.id_validation_banner.set_feedback(
            "ok",
            f"{len(ids)} lesson(s) queued: {preview}{extra}",
        )

    def _on_custom_url_changed(self, text: str) -> None:
        self._validate_custom_url(text)
        self._sync_ui_to_store()

    def _validate_custom_url(self, text: str) -> None:
        cleaned = text.strip()
        if not cleaned:
            self.url_validation_banner.set_feedback(
                "info",
                "Paste a full lesson link, for example https://edu.typewriter.at/index.php?r=typewriter/startPractise&id=500",
            )
            return
        parsed = urlparse(cleaned)
        if parsed.scheme in ("http", "https") and bool(parsed.netloc):
            self.url_validation_banner.set_feedback("ok", f"Link host: {parsed.netloc}")
        else:
            self.url_validation_banner.set_feedback(
                "error",
                "Link needs http:// or https:// and a domain name.",
            )

    def _on_open_progression_wizard(self) -> None:
        dlg = ProgressionGeneratorDialog(self)
        if dlg.exec():
            rules = dlg.build_rules()
            self._render_rules_table(rules)
            self._sync_ui_to_store()
            self._append_log(f"Filled {len(rules)} speed rule row(s).")

    def _on_clear_rules(self) -> None:
        self.rules_table.setRowCount(0)
        self._sync_ui_to_store()

    def _on_add_rule(self) -> None:
        rules = self._read_rules_from_table()
        rules.append(
            LevelRule(
                start_lesson=self.rule_start_spin.value(),
                end_lesson=self.rule_end_spin.value(),
                wpm=self.rule_wpm_spin.value(),
                error_rate=self.rule_err_spin.value(),
            )
        )
        self._render_rules_table(rules)
        self._sync_ui_to_store()

    def _on_remove_rule(self) -> None:
        selected_rows = sorted({idx.row() for idx in self.rules_table.selectedIndexes()}, reverse=True)
        for row in selected_rows:
            self.rules_table.removeRow(row)
        self._sync_ui_to_store()

    def _render_rules_table(self, rules: list[LevelRule]) -> None:
        self.rules_table.setRowCount(len(rules))
        for row, rule in enumerate(rules):
            for col, text in enumerate(
                [str(rule.start_lesson), str(rule.end_lesson), f"{rule.wpm:.1f}", f"{rule.error_rate:.1f}"]
            ):
                item = QTableWidgetItem(text)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.rules_table.setItem(row, col, item)

    def _read_rules_from_table(self) -> list[LevelRule]:
        rules: list[LevelRule] = []
        for row in range(self.rules_table.rowCount()):
            try:
                s_item = self.rules_table.item(row, 0)
                e_item = self.rules_table.item(row, 1)
                w_item = self.rules_table.item(row, 2)
                r_item = self.rules_table.item(row, 3)
                if not (s_item and e_item and w_item and r_item):
                    continue
                rules.append(
                    LevelRule(
                        start_lesson=int(s_item.text()),
                        end_lesson=int(e_item.text()),
                        wpm=float(w_item.text()),
                        error_rate=float(r_item.text()),
                    )
                )
            except ValueError:
                continue
        return rules

    # ------------------------------------------------------------------
    # Lesson Scanning & Filtering
    # ------------------------------------------------------------------

    def _populate_lessons(self, lessons: list[LessonItem]) -> None:
        self._scanned_lessons = list(lessons)
        self._syncing = True
        try:
            self.lesson_list.clear()
            prev_selected = set(self.store.snapshot().selected_lesson_urls)
            for lesson in self._scanned_lessons:
                item = QListWidgetItem(lesson.display_label())
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                checked = lesson.url in prev_selected
                item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
                item.setData(Qt.ItemDataRole.UserRole, lesson.url)
                item.setData(Qt.ItemDataRole.UserRole + 1, lesson.completed)
                item.setToolTip(lesson.url)
                self.lesson_list.addItem(item)
        finally:
            self._syncing = False

        self.scan_content_stack.setCurrentIndex(1 if self._scanned_lessons else 0)
        self._filter_lesson_list(self.lesson_filter_edit.text())
        self._update_scan_summary()
        self._sync_ui_to_store()

    def _on_lesson_check_changed(self) -> None:
        self._update_scan_summary()
        self._sync_ui_to_store()

    def _update_scan_summary(self) -> None:
        total = self.lesson_list.count()
        checked = len(self._checked_lesson_urls())
        self.scan_summary_lbl.setText(f"{checked} of {total} lesson(s) checked")

    def _set_all_lesson_checks(self, only_unfinished: bool, checked: bool) -> None:
        self._syncing = True
        try:
            for idx in range(self.lesson_list.count()):
                item = self.lesson_list.item(idx)
                if item.isHidden():
                    continue
                done = bool(item.data(Qt.ItemDataRole.UserRole + 1))
                if only_unfinished and done:
                    item.setCheckState(Qt.CheckState.Unchecked)
                else:
                    item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        finally:
            self._syncing = False
        self._update_scan_summary()
        self._sync_ui_to_store()

    def _filter_lesson_list(self, query: str) -> None:
        needle = query.strip().lower()
        for idx in range(self.lesson_list.count()):
            item = self.lesson_list.item(idx)
            item.setHidden(bool(needle) and needle not in item.text().lower())

    # ------------------------------------------------------------------
    # Button & Dialog Actions
    # ------------------------------------------------------------------

    def _on_open_legal_dialog(self) -> None:
        LegalNoticeDialog(self).exec()

    def _run_bg_action(self, fn: Callable[[], None]) -> None:
        for btn in (
            self.open_browser_btn,
            self.overview_btn,
            self.login_btn,
            self.scan_cur_btn,
            self.scan_ov_btn,
            self.empty_lessons_card.primary_btn,
            self.empty_lessons_card.secondary_btn,
        ):
            btn.setEnabled(False)

        def _target() -> None:
            try:
                fn()
            except Exception as exc:  # pragma: no cover
                self._bridge.log_signal.emit(f"[Error] {exc}")
            finally:
                self._bridge.action_done_signal.emit()

        threading.Thread(target=_target, daemon=True).start()

    def _on_async_action_done(self) -> None:
        for btn in (
            self.open_browser_btn,
            self.overview_btn,
            self.login_btn,
            self.scan_cur_btn,
            self.scan_ov_btn,
            self.empty_lessons_card.primary_btn,
            self.empty_lessons_card.secondary_btn,
        ):
            btn.setEnabled(True)

    def _on_open_browser(self) -> None:
        self._sync_ui_to_store()
        self._run_bg_action(lambda: self.engine.ensure_browser(open_base_url=True))

    def _on_open_overview(self) -> None:
        self._sync_ui_to_store()
        self._run_bg_action(self.engine.open_overview)

    def _on_fill_login(self) -> None:
        self._sync_ui_to_store()
        user = self.user_edit.text().strip()
        pw = self.pass_edit.text()
        self._run_bg_action(lambda: self.engine.fill_login(user, pw))

    def _on_scan_lessons(self, navigate_overview: bool) -> None:
        self._sync_ui_to_store()

        def _scan() -> None:
            items = self.engine.scan_lessons(navigate_overview=navigate_overview)
            self._bridge.lessons_signal.emit(items)

        self._run_bg_action(_scan)

    def _on_start(self) -> None:
        if not self.start_btn.isEnabled():
            return
        self._sync_ui_to_store()
        if self.engine.start():
            self.start_btn.setEnabled(False)
            self.pause_btn.setEnabled(True)
            self.pause_btn.setText("&Pause  (Ctrl+P)")
            self.pause_btn.setIcon(ph_icon("ph.pause-fill", self._tokens.text_on_accent))
            self.stop_btn.setEnabled(True)

    def _on_pause_resume(self) -> None:
        if not self.pause_btn.isEnabled():
            return
        if self.engine.is_paused:
            self.engine.resume()
            self.pause_btn.setText("&Pause  (Ctrl+P)")
            self.pause_btn.setIcon(ph_icon("ph.pause-fill", self._tokens.text_on_accent))
        else:
            self.engine.pause()
            self.pause_btn.setText("&Resume  (Ctrl+P)")
            self.pause_btn.setIcon(ph_icon("ph.play-fill", self._tokens.text_on_accent))

    def _on_stop(self) -> None:
        if not self.stop_btn.isEnabled() and not self.engine.is_running:
            return
        self.engine.stop()
        self.start_btn.setEnabled(True)
        self.pause_btn.setEnabled(False)
        self.pause_btn.setText("&Pause  (Ctrl+P)")
        self.pause_btn.setIcon(ph_icon("ph.pause-fill", self._tokens.text_on_accent))
        self.stop_btn.setEnabled(False)

    def _on_save_settings(self) -> None:
        self._sync_ui_to_store()
        self.store.save()
        self._append_log("Settings saved.")

    # ------------------------------------------------------------------
    # Status Updates & Lifecycle
    # ------------------------------------------------------------------

    def _append_log(self, line: str) -> None:
        self.log_view.appendPlainText(line)

    def _render_stats(self, stats: LiveStats) -> None:
        self.status_badge.set_state(stats.state)
        self.card_lesson.set_value(stats.current_lesson)
        self.card_wpm.set_value(f"{stats.effective_wpm:.1f} WPM")
        self.card_chars.set_value(f"{stats.chars_typed} / {stats.chars_total}")
        self.card_errors.set_value(str(stats.errors_made))
        self.card_completed.set_value(str(stats.lessons_completed))

        if stats.chars_total > 0:
            done_in_lesson = max(0, stats.chars_total - stats.chars_remaining)
            pct = int(min(100, round((done_in_lesson / stats.chars_total) * 100)))
            self.progress_bar.setValue(pct)
            self.progress_bar.setFormat(f"%p% ({stats.chars_remaining} left)")
        elif stats.state in ("Idle", "Starting"):
            self.progress_bar.setValue(0)
            self.progress_bar.setFormat("%p%")

        if stats.state in ("Idle", "Finished", "Stopped"):
            self.start_btn.setEnabled(True)
            self.pause_btn.setEnabled(False)
            self.pause_btn.setText("&Pause  (Ctrl+P)")
            self.pause_btn.setIcon(ph_icon("ph.pause-fill", self._tokens.text_on_accent))
            self.stop_btn.setEnabled(False)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._sync_ui_to_store()
        try:
            self.store.save()
        except OSError:
            pass
        self.engine.stop()
        super().closeEvent(event)


def launch_gui() -> int:
    """Start QApplication and open the main window."""
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("Typewriter Bot")
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")

    win = MainWindow()
    win.show()
    return int(app.exec())
