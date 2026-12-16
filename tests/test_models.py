"""Tests for models, ID range parser, and SettingsStore."""

from __future__ import annotations

from pathlib import Path
import pytest

from typewriter_bot.models import (
    DEFAULT_BASE_URL,
    LessonItem,
    LevelRule,
    SettingsStore,
    TypingSettings,
    parse_id_spec,
)


def test_parse_id_spec_ranges_and_dedup() -> None:
    assert parse_id_spec("1-3, 5, 2, 8-6") == [1, 2, 3, 5, 8, 7, 6]
    assert parse_id_spec("  500 ") == [500]
    assert parse_id_spec("") == []


def test_parse_id_spec_invalid_raises() -> None:
    with pytest.raises(ValueError):
        parse_id_spec("1-abc")
    with pytest.raises(ValueError):
        parse_id_spec("foo")


def test_settings_store_roundtrip(tmp_path: Path) -> None:
    cfg_path = tmp_path / "settings.json"
    initial = TypingSettings(
        wpm=82.5,
        error_rate=2.4,
        lesson_mode="id_range",
        lesson_id_spec="10-15",
        level_rules=[LevelRule(start_lesson=1, end_lesson=10, wpm=55.0, error_rate=3.0)],
    )
    store = SettingsStore(initial=initial, path=cfg_path)
    store.save()

    loaded = SettingsStore.load(cfg_path)
    assert loaded.base_url == DEFAULT_BASE_URL
    assert loaded.wpm == 82.5
    assert loaded.error_rate == 2.4
    assert loaded.lesson_mode == "id_range"
    assert loaded.lesson_id_spec == "10-15"
    assert len(loaded.level_rules) == 1
    assert loaded.level_rules[0].matches(5)
    assert not loaded.level_rules[0].matches(11)


def test_lesson_item_display_label() -> None:
    item = LessonItem(lesson_id="500", number=12, title="Grundstellung asdf jklö", url="https://edu.typewriter.at/?id=500", completed=True)
    assert item.display_label() == "Lesson 12: Grundstellung asdf jklö [Done]"
