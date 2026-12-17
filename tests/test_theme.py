"""Automated WCAG 2.2 AA and AAA contrast audits for all design-system themes."""

from __future__ import annotations

import pytest

from typewriter_bot.theme import THEMES, ColorTokens, build_stylesheet, contrast_ratio


def _semantic_pairs(t: ColorTokens) -> list[tuple[str, str, str]]:
    return [
        ("text_primary on bg_canvas", t.text_primary, t.bg_canvas),
        ("text_primary on bg_surface", t.text_primary, t.bg_surface),
        ("text_primary on bg_input", t.text_primary, t.bg_input),
        ("text_secondary on bg_surface", t.text_secondary, t.bg_surface),
        ("text_muted on bg_surface", t.text_muted, t.bg_surface),
        ("text_on_accent on accent_primary", t.text_on_accent, t.accent_primary),
        ("text_on_accent on action_start", t.text_on_accent, t.action_start),
        ("text_on_accent on action_pause", t.text_on_accent, t.action_pause),
        ("text_on_accent on action_stop", t.text_on_accent, t.action_stop),
        ("status_idle", t.status_idle_fg, t.status_idle_bg),
        ("status_active", t.status_active_fg, t.status_active_bg),
        ("status_warn", t.status_warn_fg, t.status_warn_bg),
        ("status_error", t.status_error_fg, t.status_error_bg),
    ]


@pytest.mark.parametrize("theme_name,min_ratio", [("dark", 4.5), ("light", 4.5), ("high_contrast", 7.0)])
def test_wcag_contrast_compliance(theme_name: str, min_ratio: float) -> None:
    tokens = THEMES[theme_name]
    for label, fg, bg in _semantic_pairs(tokens):
        ratio = contrast_ratio(fg, bg)
        assert ratio >= min_ratio, f"{theme_name} failed WCAG ({ratio:.2f} < {min_ratio}) on {label}"


def test_stylesheet_generation_for_all_themes() -> None:
    for tokens in THEMES.values():
        css = build_stylesheet(tokens)
        assert tokens.bg_canvas in css
        assert tokens.border_focus in css
