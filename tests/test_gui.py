"""Headless Qt6 GUI, Phosphor vector icons, presets, validation, and copy tests."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_API", "pyside6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLineEdit

from typewriter_bot.__main__ import main
from typewriter_bot.gui import MainWindow
from typewriter_bot.models import LessonItem, LiveStats, SettingsStore, TypingSettings
from typewriter_bot.widgets import TYPING_PRESETS, LegalNoticeDialog, ProgressionGeneratorDialog


def test_gui_icons_presets_themes_and_validation(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    store = SettingsStore(initial=TypingSettings(), path=tmp_path / "settings.json")
    win = MainWindow(store=store)

    # Verify screen-reader accessible names on key interactive controls
    for widget in (
        win.theme_combo,
        win.url_edit,
        win.browser_combo,
        win.wpm_slider,
        win.wpm_spin,
        win.err_slider,
        win.err_spin,
        win.mode_combo,
        win.progress_bar,
        win.status_badge,
    ):
        assert widget.accessibleName().strip() != ""

    # Verify Phosphor vector icons rendered onto buttons, tabs, and badges
    assert not win.windowIcon().isNull()
    assert not win.open_browser_btn.icon().isNull()
    assert not win.start_btn.icon().isNull()
    assert not win.pause_btn.icon().isNull()
    assert not win.stop_btn.icon().isNull()
    assert not win.tabs.tabIcon(0).isNull()
    assert not win.tabs.tabIcon(1).isNull()
    assert not win.tabs.tabIcon(2).isNull()
    assert win.status_badge.icon_lbl.pixmap() is not None
    assert not win.status_badge.icon_lbl.pixmap().isNull()

    # Test preset selection and active highlight
    fast_preset = TYPING_PRESETS[2]
    win._apply_preset(fast_preset)
    snap = store.snapshot()
    assert snap.wpm == fast_preset.wpm
    assert snap.error_rate == fast_preset.error_rate
    assert bool(win.preset_bar.buttons[fast_preset.key].property("presetActive")) is True

    # Manual slider adjustment clears preset highlight and updates CPM label
    win.wpm_slider.setValue(95)
    win.err_slider.setValue(32)
    app.processEvents()
    assert store.snapshot().wpm == 95.0
    assert abs(store.snapshot().error_rate - 3.2) < 1e-6
    assert "475 CPM" in win.cpm_label.text()
    assert bool(win.preset_bar.buttons[fast_preset.key].property("presetActive")) is False

    # Cycle themes Dark -> Light -> High Contrast -> Dark (recoloring vector icons)
    assert store.snapshot().theme == "dark"
    win.cycle_theme()
    assert store.snapshot().theme == "light"
    win.cycle_theme()
    assert store.snapshot().theme == "high_contrast"
    win.cycle_theme()
    assert store.snapshot().theme == "dark"

    # Password visibility toggle updates echo mode and eye icon
    assert win.pass_edit.echoMode() == QLineEdit.EchoMode.Password
    win.toggle_pw_btn.setChecked(True)
    assert win.pass_edit.echoMode() == QLineEdit.EchoMode.Normal

    # Empty state switches to scanned checklist once lessons arrive
    assert win.scan_content_stack.currentIndex() == 0
    win._populate_lessons(
        [
            LessonItem(lesson_id="1", number=1, title="Intro", url="https://edu.typewriter.at/?id=1", completed=True),
            LessonItem(lesson_id="2", number=2, title="Home Row", url="https://edu.typewriter.at/?id=2", completed=False),
        ]
    )
    assert win.scan_content_stack.currentIndex() == 1
    win._set_all_lesson_checks(only_unfinished=True, checked=True)
    assert store.snapshot().selected_lesson_urls == ["https://edu.typewriter.at/?id=2"]
    assert "1 of 2" in win.scan_summary_lbl.text()

    # Live validation banners use Phosphor vector status icons
    win.id_spec_edit.setText("500-503")
    assert win.id_validation_banner.kind == "ok"
    assert win.id_validation_banner.icon_name == "ph.check-circle-fill"

    win.id_spec_edit.setText("500-bad")
    assert win.id_validation_banner.kind == "error"
    assert win.id_validation_banner.icon_name == "ph.warning-circle-fill"

    win.custom_url_edit.setText("not-a-url")
    assert win.url_validation_banner.kind == "error"
    win.custom_url_edit.setText("https://edu.typewriter.at/index.php?r=typewriter/startPractise&id=500")
    assert win.url_validation_banner.kind == "ok"

    # StatusBadge switches Phosphor icon when typing starts
    win._render_stats(
        LiveStats(
            state="Typing",
            current_lesson="Lesson 4",
            chars_typed=25,
            chars_remaining=75,
            chars_total=100,
            effective_wpm=64.2,
            errors_made=1,
            lessons_completed=0,
        )
    )
    assert win.status_badge.icon_name == "ph.record-fill"
    assert win.status_badge.text() == "Typing"
    assert win.progress_bar.value() == 25

    win.close()


def test_progression_generator_and_legal_dialog() -> None:
    _ = QApplication.instance() or QApplication([])
    wiz = ProgressionGeneratorDialog()
    wiz.start_lesson.setValue(1)
    wiz.end_lesson.setValue(30)
    wiz.band_size.setValue(10)
    wiz.start_wpm.setValue(40.0)
    wiz.end_wpm.setValue(80.0)
    wiz.start_err.setValue(3.0)
    wiz.end_err.setValue(1.0)
    rules = wiz.build_rules()

    assert len(rules) == 3
    assert (rules[0].start_lesson, rules[0].end_lesson, rules[0].wpm, rules[0].error_rate) == (1, 10, 40.0, 3.0)
    assert (rules[1].start_lesson, rules[1].end_lesson, rules[1].wpm, rules[1].error_rate) == (11, 20, 60.0, 2.0)
    assert (rules[2].start_lesson, rules[2].end_lesson, rules[2].wpm, rules[2].error_rate) == (21, 30, 80.0, 1.0)
    wiz.close()

    legal = LegalNoticeDialog()
    assert legal.windowTitle() != ""
    legal.close()


def test_no_em_dashes_or_pseudo_icon_glyphs_in_copy() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    targets = list((repo_root / "src").rglob("*.py")) + [
        repo_root / "README.md",
        repo_root / "LEGAL_NOTICE.md",
    ]
    banned_chars = ("—", "–", "○", "◔", "●", "❚", "■", "⚠", "ℹ")
    for path in targets:
        content = path.read_text(encoding="utf-8")
        for ch in banned_chars:
            assert ch not in content, f"Found banned character {ch!r} in {path}"


def test_cli_self_test_and_version() -> None:
    assert main(["--version"]) == 0
    assert main(["--self-test"]) == 0
