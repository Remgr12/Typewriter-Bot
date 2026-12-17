"""Token-based design system, multi-theme palettes, and WCAG 2.2 contrast utilities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class ColorTokens:
    """Semantic color tokens for a UI theme (all hex `#RRGGBB`)."""

    name: str
    bg_canvas: str
    bg_surface: str
    bg_elevated: str
    bg_input: str
    border_subtle: str
    border_strong: str
    border_focus: str

    text_primary: str
    text_secondary: str
    text_muted: str
    text_on_accent: str

    accent_primary: str
    accent_primary_hover: str

    action_start: str
    action_start_hover: str
    action_pause: str
    action_pause_hover: str
    action_stop: str
    action_stop_hover: str

    status_idle_bg: str
    status_idle_fg: str
    status_active_bg: str
    status_active_fg: str
    status_warn_bg: str
    status_warn_fg: str
    status_error_bg: str
    status_error_fg: str


@dataclass(frozen=True, slots=True)
class ScaleTokens:
    """8px-grid spacing, typography, and elevation/radius tokens."""

    space_xs: int = 4
    space_sm: int = 8
    space_md: int = 12
    space_lg: int = 16
    space_xl: int = 24

    radius_sm: int = 6
    radius_md: int = 8
    radius_pill: int = 12

    font_xs: int = 11
    font_sm: int = 12
    font_md: int = 13
    font_lg: int = 15
    font_xl: int = 18


SCALE: Final[ScaleTokens] = ScaleTokens()

DARK_TOKENS: Final[ColorTokens] = ColorTokens(
    name="dark",
    bg_canvas="#0f1218",
    bg_surface="#161b24",
    bg_elevated="#1e2532",
    bg_input="#0b0e13",
    border_subtle="#283142",
    border_strong="#3a475e",
    border_focus="#6ea0ff",
    text_primary="#f1f5fb",
    text_secondary="#c3cde0",
    text_muted="#95a3bc",
    text_on_accent="#ffffff",
    accent_primary="#2b64d8",
    accent_primary_hover="#3875f0",
    action_start="#177245",
    action_start_hover="#1d8a54",
    action_pause="#8f580a",
    action_pause_hover="#ab6a0e",
    action_stop="#9e242f",
    action_stop_hover="#bc2d3a",
    status_idle_bg="#222a38",
    status_idle_fg="#d5deed",
    status_active_bg="#124e31",
    status_active_fg="#b9f6d5",
    status_warn_bg="#543709",
    status_warn_fg="#ffe2a8",
    status_error_bg="#591820",
    status_error_fg="#ffc4cb",
)

LIGHT_TOKENS: Final[ColorTokens] = ColorTokens(
    name="light",
    bg_canvas="#f3f5f9",
    bg_surface="#ffffff",
    bg_elevated="#e9eef6",
    bg_input="#ffffff",
    border_subtle="#cfd7e6",
    border_strong="#9eacc4",
    border_focus="#1a56db",
    text_primary="#111827",
    text_secondary="#334155",
    text_muted="#4b5563",
    text_on_accent="#ffffff",
    accent_primary="#1d58c8",
    accent_primary_hover="#1747a6",
    action_start="#146c43",
    action_start_hover="#0f5132",
    action_pause="#8c5300",
    action_pause_hover="#704200",
    action_stop="#a51d2a",
    action_stop_hover="#841722",
    status_idle_bg="#e2e8f0",
    status_idle_fg="#1e293b",
    status_active_bg="#d1fae5",
    status_active_fg="#065f46",
    status_warn_bg="#fef3c7",
    status_warn_fg="#78350f",
    status_error_bg="#fee2e2",
    status_error_fg="#7f1d1d",
)

HIGH_CONTRAST_TOKENS: Final[ColorTokens] = ColorTokens(
    name="high_contrast",
    bg_canvas="#000000",
    bg_surface="#0a0a0a",
    bg_elevated="#141414",
    bg_input="#000000",
    border_subtle="#8c8c8c",
    border_strong="#ffffff",
    border_focus="#ffdd00",
    text_primary="#ffffff",
    text_secondary="#f0f0f0",
    text_muted="#dcdcdc",
    text_on_accent="#000000",
    accent_primary="#5cc8ff",
    accent_primary_hover="#8ad8ff",
    action_start="#4ce08a",
    action_start_hover="#75eaa5",
    action_pause="#ffbe3b",
    action_pause_hover="#ffd06b",
    action_stop="#ff6b78",
    action_stop_hover="#ff8f99",
    status_idle_bg="#1f1f1f",
    status_idle_fg="#ffffff",
    status_active_bg="#003d1f",
    status_active_fg="#7dffb3",
    status_warn_bg="#422c00",
    status_warn_fg="#ffe082",
    status_error_bg="#4a0009",
    status_error_fg="#ffb3ba",
)

THEMES: Final[dict[str, ColorTokens]] = {
    "dark": DARK_TOKENS,
    "light": LIGHT_TOKENS,
    "high_contrast": HIGH_CONTRAST_TOKENS,
}


def get_theme(name: str) -> ColorTokens:
    return THEMES.get(name.lower().strip(), DARK_TOKENS)


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {hex_color!r}")
    return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)


def relative_luminance(hex_color: str) -> float:
    """Compute WCAG 2.x relative luminance for `#RRGGBB`."""
    r, g, b = hex_to_rgb(hex_color)
    channels: list[float] = []
    for val in (r, g, b):
        s = val / 255.0
        channels.append(s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """Return WCAG 2.x contrast ratio (`1.0` .. `21.0`) between two hex colors."""
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def build_stylesheet(t: ColorTokens, s: ScaleTokens = SCALE) -> str:
    """Compile semantic design tokens into a cross-platform Qt6 stylesheet."""
    return f"""
QMainWindow, QDialog {{
    background-color: {t.bg_canvas};
    color: {t.text_primary};
    font-size: {s.font_md}px;
}}
QWidget {{
    color: {t.text_primary};
    font-size: {s.font_md}px;
}}
QGroupBox {{
    background-color: {t.bg_surface};
    border: 1px solid {t.border_subtle};
    border-radius: {s.radius_md}px;
    margin-top: {s.space_md}px;
    padding: {s.space_md}px;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: {s.space_md}px;
    padding: 0 6px;
    color: {t.text_secondary};
    font-size: {s.font_sm}px;
    font-weight: 700;
}}
QTabWidget::pane {{
    background-color: {t.bg_surface};
    border: 1px solid {t.border_subtle};
    border-radius: {s.radius_md}px;
    top: -1px;
}}
QTabBar::tab {{
    background-color: {t.bg_elevated};
    color: {t.text_secondary};
    border: 1px solid {t.border_subtle};
    border-bottom: none;
    padding: 8px 18px;
    margin-right: 4px;
    border-top-left-radius: {s.radius_sm}px;
    border-top-right-radius: {s.radius_sm}px;
    min-height: 20px;
}}
QTabBar::tab:selected {{
    background-color: {t.bg_surface};
    color: {t.text_primary};
    border-color: {t.border_strong};
    font-weight: 700;
}}
QTabBar::tab:focus {{
    border: 2px solid {t.border_focus};
}}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QListWidget, QTableWidget {{
    background-color: {t.bg_input};
    border: 1px solid {t.border_subtle};
    border-radius: {s.radius_sm}px;
    padding: 6px 10px;
    color: {t.text_primary};
    selection-background-color: {t.accent_primary};
    selection-color: {t.text_on_accent};
    min-height: 20px;
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus,
QPlainTextEdit:focus, QListWidget:focus, QTableWidget:focus {{
    border: 2px solid {t.border_focus};
}}
QHeaderView::section {{
    background-color: {t.bg_elevated};
    color: {t.text_secondary};
    border: none;
    border-bottom: 1px solid {t.border_subtle};
    padding: 6px 8px;
    font-weight: 600;
}}
QPushButton {{
    background-color: {t.bg_elevated};
    color: {t.text_primary};
    border: 1px solid {t.border_strong};
    border-radius: {s.radius_sm}px;
    padding: 7px 14px;
    min-height: 20px;
    font-weight: 600;
}}
QPushButton:hover {{
    border-color: {t.border_focus};
}}
QPushButton:focus {{
    border: 2px solid {t.border_focus};
}}
QPushButton:disabled {{
    background-color: {t.bg_surface};
    color: {t.text_muted};
    border-color: {t.border_subtle};
}}
QPushButton#primaryAccentBtn {{
    background-color: {t.accent_primary};
    color: {t.text_on_accent};
    border-color: {t.accent_primary};
}}
QPushButton#primaryAccentBtn:hover {{
    background-color: {t.accent_primary_hover};
}}
QPushButton#startBtn {{
    background-color: {t.action_start};
    color: {t.text_on_accent};
    border-color: {t.action_start};
    font-size: {s.font_lg}px;
    padding: 8px 18px;
}}
QPushButton#startBtn:hover {{
    background-color: {t.action_start_hover};
}}
QPushButton#pauseBtn {{
    background-color: {t.action_pause};
    color: {t.text_on_accent};
    border-color: {t.action_pause};
}}
QPushButton#pauseBtn:hover {{
    background-color: {t.action_pause_hover};
}}
QPushButton#stopBtn {{
    background-color: {t.action_stop};
    color: {t.text_on_accent};
    border-color: {t.action_stop};
}}
QPushButton#stopBtn:hover {{
    background-color: {t.action_stop_hover};
}}
QPushButton[presetActive="true"] {{
    background-color: {t.accent_primary};
    color: {t.text_on_accent};
    border: 2px solid {t.border_focus};
}}
QFrame#statCard {{
    background-color: {t.bg_elevated};
    border: 1px solid {t.border_subtle};
    border-radius: {s.radius_md}px;
    padding: 6px 10px;
}}
QFrame#emptyStateCard {{
    background-color: {t.bg_elevated};
    border: 1px dashed {t.border_strong};
    border-radius: {s.radius_md}px;
    padding: 18px;
}}
QLabel#mutedHint {{
    color: {t.text_muted};
    font-size: {s.font_sm}px;
}}
QProgressBar {{
    background-color: {t.bg_input};
    border: 1px solid {t.border_subtle};
    border-radius: {s.radius_sm}px;
    text-align: center;
    min-height: 20px;
    font-weight: 600;
}}
QProgressBar::chunk {{
    background-color: {t.accent_primary};
    border-radius: 4px;
}}
QSlider::groove:horizontal {{
    height: 6px;
    background: {t.bg_elevated};
    border: 1px solid {t.border_subtle};
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: {t.accent_primary};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: {t.text_primary};
    border: 2px solid {t.accent_primary};
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 9px;
}}
QSlider:focus::handle:horizontal {{
    border: 2px solid {t.border_focus};
}}
"""
