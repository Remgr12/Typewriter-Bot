"""Reusable Qt6 UI components using Phosphor vector icons."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .icons import ph_icon, ph_pixmap
from .models import CONFIG_DIR, LevelRule
from .theme import DARK_TOKENS, SCALE, ColorTokens


@dataclass(frozen=True, slots=True)
class TypingPreset:
    """Saved speed and mistake profile."""

    key: str
    label: str
    wpm: float
    error_rate: float
    jitter_pct: float
    reaction_ms: int
    summary: str


TYPING_PRESETS: Final[tuple[TypingPreset, ...]] = (
    TypingPreset("beginner", "Slow (35 WPM)", 35.0, 3.2, 24.0, 230, "35 WPM with 3.2% mistakes"),
    TypingPreset("student", "Normal (55 WPM)", 55.0, 1.8, 19.0, 175, "55 WPM with 1.8% mistakes"),
    TypingPreset("confident", "Fast (78 WPM)", 78.0, 1.1, 15.0, 145, "78 WPM with 1.1% mistakes"),
    TypingPreset("expert", "Very fast (105 WPM)", 105.0, 0.6, 12.0, 120, "105 WPM with 0.6% mistakes"),
)

STATE_ICONS: Final[dict[str, str]] = {
    "Idle": "ph.circle",
    "Starting": "ph.hourglass-medium",
    "Typing": "ph.record-fill",
    "Paused": "ph.pause-fill",
    "Finished": "ph.check-circle-fill",
    "Stopped": "ph.stop-fill",
}

BANNER_ICONS: Final[dict[str, str]] = {
    "ok": "ph.check-circle-fill",
    "error": "ph.warning-circle-fill",
    "info": "ph.info-fill",
}


class StatusBadge(QFrame):
    """Status pill pairing a Phosphor vector icon with a text label."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = "Idle"
        self._tokens = DARK_TOKENS
        self.icon_name = STATE_ICONS["Idle"]

        row = QHBoxLayout(self)
        row.setContentsMargins(10, 4, 10, 4)
        row.setSpacing(6)
        row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(16, 16)
        self.text_lbl = QLabel("Idle")

        row.addWidget(self.icon_lbl)
        row.addWidget(self.text_lbl)

        self.setAccessibleName("Current status")
        self.set_state("Idle")

    def text(self) -> str:
        return self.text_lbl.text()

    def apply_tokens(self, tokens: ColorTokens) -> None:
        self._tokens = tokens
        self.set_state(self._state)

    def set_state(self, state: str) -> None:
        self._state = state
        self.icon_name = STATE_ICONS.get(state, "ph.circle")
        self.text_lbl.setText(state)
        self.setAccessibleDescription(f"Status: {state}")

        t = self._tokens
        if state in ("Typing", "Finished"):
            bg, fg = t.status_active_bg, t.status_active_fg
        elif state in ("Paused", "Starting"):
            bg, fg = t.status_warn_bg, t.status_warn_fg
        elif state == "Stopped":
            bg, fg = t.status_error_bg, t.status_error_fg
        else:
            bg, fg = t.status_idle_bg, t.status_idle_fg

        self.icon_lbl.setPixmap(ph_pixmap(self.icon_name, fg, 15))
        self.text_lbl.setStyleSheet(
            f"background: transparent; border: none; color: {fg}; "
            f"font-weight: 700; font-size: {SCALE.font_sm}px;"
        )
        self.icon_lbl.setStyleSheet("background: transparent; border: none;")
        self.setStyleSheet(
            f"StatusBadge {{ background-color: {bg}; border: 1px solid {fg}; "
            f"border-radius: {SCALE.radius_pill}px; }}"
        )


class StatCard(QFrame):
    """Small summary tile with an optional Phosphor header icon."""

    def __init__(
        self,
        caption: str,
        initial: str = "-",
        icon_name: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("statCard")
        self._caption_text = caption
        self._icon_name = icon_name

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(2)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(5)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(14, 14)
        self.icon_lbl.setVisible(bool(icon_name))

        self.caption_lbl = QLabel(caption)
        self.caption_lbl.setObjectName("mutedHint")

        if icon_name:
            top.addWidget(self.icon_lbl)
        top.addWidget(self.caption_lbl, stretch=1)

        self.value_lbl = QLabel(initial)
        self.value_lbl.setStyleSheet(f"font-size: {SCALE.font_lg}px; font-weight: 700;")

        layout.addLayout(top)
        layout.addWidget(self.value_lbl)

        self.setAccessibleName(caption)
        self.apply_tokens(DARK_TOKENS)
        self.set_value(initial)

    def apply_tokens(self, tokens: ColorTokens) -> None:
        if self._icon_name:
            self.icon_lbl.setPixmap(ph_pixmap(self._icon_name, tokens.text_muted, 14))

    def set_value(self, text: str) -> None:
        self.value_lbl.setText(text)
        self.setAccessibleDescription(f"{self._caption_text}: {text}")


class PresetBar(QWidget):
    """Row of preset speed buttons with Phosphor gauge icons."""

    def __init__(self, on_select: Callable[[TypingPreset], None], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._on_select = on_select
        self._tokens = DARK_TOKENS
        self.buttons: dict[str, QPushButton] = {}

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        for preset in TYPING_PRESETS:
            btn = QPushButton(preset.label)
            btn.setIconSize(QSize(15, 15))
            btn.setToolTip(preset.summary)
            btn.setAccessibleName(f"Preset {preset.label}")
            btn.setAccessibleDescription(preset.summary)
            btn.clicked.connect(lambda _checked=False, p=preset: self._on_select(p))
            self.buttons[preset.key] = btn
            row.addWidget(btn)

        self._refresh_button_icons()

    def apply_tokens(self, tokens: ColorTokens) -> None:
        self._tokens = tokens
        self._refresh_button_icons()

    def _refresh_button_icons(self) -> None:
        for btn in self.buttons.values():
            active = bool(btn.property("presetActive"))
            color = self._tokens.text_on_accent if active else self._tokens.text_primary
            btn.setIcon(ph_icon("ph.gauge", color))

    def sync_active(self, wpm: float, error_rate: float, jitter_pct: float) -> None:
        changed = False
        for preset in TYPING_PRESETS:
            matched = (
                abs(wpm - preset.wpm) < 0.15
                and abs(error_rate - preset.error_rate) < 0.08
                and abs(jitter_pct - preset.jitter_pct) < 0.6
            )
            btn = self.buttons[preset.key]
            if bool(btn.property("presetActive")) != matched:
                btn.setProperty("presetActive", matched)
                btn.style().unpolish(btn)
                btn.style().polish(btn)
                changed = True
        if changed:
            self._refresh_button_icons()


class EmptyStateCard(QFrame):
    """Shown in the lesson picker before the user scans a page."""

    def __init__(
        self,
        on_scan_overview: Callable[[], None],
        on_scan_current: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("emptyStateCard")
        self.setAccessibleName("No lessons loaded")

        v = QVBoxLayout(self)
        v.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.setSpacing(8)

        self.hero_icon = QLabel()
        self.hero_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel("No lessons loaded yet")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"font-size: {SCALE.font_lg}px; font-weight: 700;")

        body = QLabel(
            "Sign in on edu.typewriter.at in the browser window, then scan your overview "
            "page to pick lessons from a list."
        )
        body.setObjectName("mutedHint")
        body.setWordWrap(True)
        body.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_row = QHBoxLayout()
        btn_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.primary_btn = QPushButton("Open Overview && Scan")
        self.primary_btn.setObjectName("primaryAccentBtn")
        self.primary_btn.setIconSize(QSize(16, 16))
        self.primary_btn.clicked.connect(on_scan_overview)

        self.secondary_btn = QPushButton("Scan Current Page")
        self.secondary_btn.setIconSize(QSize(16, 16))
        self.secondary_btn.clicked.connect(on_scan_current)

        btn_row.addWidget(self.primary_btn)
        btn_row.addWidget(self.secondary_btn)

        v.addWidget(self.hero_icon)
        v.addWidget(title)
        v.addWidget(body)
        v.addLayout(btn_row)

        self.apply_tokens(DARK_TOKENS)

    def apply_tokens(self, tokens: ColorTokens) -> None:
        self.hero_icon.setPixmap(ph_pixmap("ph.books", tokens.text_muted, 34))
        self.primary_btn.setIcon(ph_icon("ph.arrows-clockwise", tokens.text_on_accent))
        self.secondary_btn.setIcon(ph_icon("ph.magnifying-glass", tokens.text_primary))


class ValidationBanner(QFrame):
    """Inline validation bar with a Phosphor status icon and plain message."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tokens = DARK_TOKENS
        self.kind = "info"
        self.icon_name = BANNER_ICONS["info"]

        row = QHBoxLayout(self)
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(8)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(16, 16)

        self.text_lbl = QLabel("")
        self.text_lbl.setWordWrap(True)

        row.addWidget(self.icon_lbl)
        row.addWidget(self.text_lbl, stretch=1)

        self.setAccessibleName("Validation status")

    def text(self) -> str:
        return self.text_lbl.text()

    def apply_tokens(self, tokens: ColorTokens) -> None:
        self._tokens = tokens
        self._restyle()

    def set_feedback(self, kind: str, message: str) -> None:
        self.kind = kind
        self.icon_name = BANNER_ICONS.get(kind, "ph.info-fill")
        self.text_lbl.setText(message)
        self.setAccessibleDescription(f"{kind}: {message}")
        self._restyle()

    def _restyle(self) -> None:
        t = self._tokens
        if self.kind == "ok":
            bg, fg = t.status_active_bg, t.status_active_fg
        elif self.kind == "error":
            bg, fg = t.status_error_bg, t.status_error_fg
        else:
            bg, fg = t.status_idle_bg, t.status_idle_fg

        self.icon_lbl.setPixmap(ph_pixmap(self.icon_name, fg, 16))
        self.icon_lbl.setStyleSheet("background: transparent; border: none;")
        self.text_lbl.setStyleSheet(
            f"background: transparent; border: none; color: {fg}; "
            f"font-size: {SCALE.font_sm}px; font-weight: 600;"
        )
        self.setStyleSheet(
            f"ValidationBanner {{ background-color: {bg}; border-radius: {SCALE.radius_sm}px; }}"
        )


class ProgressionGeneratorDialog(QDialog):
    """Dialog that fills the speed rules table with gradual steps across lessons."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Fill Speed Ramp")
        self.setModal(True)
        self.resize(400, 260)

        form = QFormLayout(self)
        form.setSpacing(10)

        self.start_lesson = QSpinBox()
        self.start_lesson.setRange(1, 9999)
        self.start_lesson.setValue(1)

        self.end_lesson = QSpinBox()
        self.end_lesson.setRange(1, 9999)
        self.end_lesson.setValue(50)

        self.band_size = QSpinBox()
        self.band_size.setRange(1, 500)
        self.band_size.setValue(10)
        self.band_size.setSuffix(" lessons")

        self.start_wpm = QDoubleSpinBox()
        self.start_wpm.setRange(5.0, 350.0)
        self.start_wpm.setValue(45.0)
        self.start_wpm.setSuffix(" WPM")

        self.end_wpm = QDoubleSpinBox()
        self.end_wpm.setRange(5.0, 350.0)
        self.end_wpm.setValue(85.0)
        self.end_wpm.setSuffix(" WPM")

        self.start_err = QDoubleSpinBox()
        self.start_err.setRange(0.0, 25.0)
        self.start_err.setDecimals(1)
        self.start_err.setValue(2.6)
        self.start_err.setSuffix(" %")

        self.end_err = QDoubleSpinBox()
        self.end_err.setRange(0.0, 25.0)
        self.end_err.setDecimals(1)
        self.end_err.setValue(1.0)
        self.end_err.setSuffix(" %")

        form.addRow("First lesson:", self.start_lesson)
        form.addRow("Last lesson:", self.end_lesson)
        form.addRow("Group size:", self.band_size)
        form.addRow("Start speed:", self.start_wpm)
        form.addRow("End speed:", self.end_wpm)
        form.addRow("Start mistakes:", self.start_err)
        form.addRow("End mistakes:", self.end_err)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def build_rules(self) -> list[LevelRule]:
        low = min(self.start_lesson.value(), self.end_lesson.value())
        high = max(self.start_lesson.value(), self.end_lesson.value())
        step = max(1, self.band_size.value())

        bands: list[tuple[int, int]] = []
        cur = low
        while cur <= high:
            bands.append((cur, min(high, cur + step - 1)))
            cur += step

        count = len(bands)
        rules: list[LevelRule] = []
        for idx, (b_start, b_end) in enumerate(bands):
            t = 0.0 if count <= 1 else idx / (count - 1)
            wpm = round(self.start_wpm.value() + t * (self.end_wpm.value() - self.start_wpm.value()), 1)
            err = round(self.start_err.value() + t * (self.end_err.value() - self.start_err.value()), 1)
            rules.append(LevelRule(start_lesson=b_start, end_lesson=b_end, wpm=wpm, error_rate=err))
        return rules


NOTES_AND_LEGAL_TEXT: Final[str] = f"""Keyboard Shortcuts

F5 or Ctrl+Enter starts typing. Ctrl+P pauses or resumes. Esc stops the current run right away. Ctrl+B opens the browser window, Ctrl+L scans the open page for lessons, Ctrl+S saves your settings, and Ctrl+T switches the color theme.

Local Files and Privacy

Everything in this program stays on your computer. There are no analytics calls or outside servers controlled by this app. Your settings live in {CONFIG_DIR / "settings.json"}. If you type a password into the login box, it stays in memory while the window is open and never gets written to disk.

When "Keep session" is checked, your browser keeps its login cookies inside {CONFIG_DIR / "profiles"}. If you want a clean slate later, uncheck that box and delete the {CONFIG_DIR} folder.

Legal Notice and Terms

This project is independent open-source software under the MIT License. It has no connection to typewriter.at, edu.typewriter.at, the University College of Teacher Education Vorarlberg, or the Austrian Ministry of Education.

Using a bot on a school typing site can break class rules or the site's terms of use. Check what rules apply to your account before you run it, because whatever happens with your account is on you. The program opens a normal browser window and leaves sign-in pages and security checks to you. It comes as-is under the MIT License without warranties.

This is a template for informational purposes. Consult with a qualified attorney for legal advice specific to your situation.
"""


class LegalNoticeDialog(QDialog):
    """Dialog showing keyboard shortcuts, local storage details, and legal notes."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Shortcuts & Legal Notes")
        self.setModal(True)
        self.resize(580, 440)

        layout = QVBoxLayout(self)
        viewer = QPlainTextEdit()
        viewer.setReadOnly(True)
        viewer.setPlainText(NOTES_AND_LEGAL_TEXT)
        viewer.setAccessibleName("Shortcuts, privacy, and legal notes")
        layout.addWidget(viewer)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)
