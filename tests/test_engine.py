"""Tests for TypewriterEngine DOM automation using a mock WebDriver."""

from __future__ import annotations

import random
from unittest.mock import patch

from selenium.webdriver.common.keys import Keys

from typewriter_bot.engine import (
    JS_CHECK_GATE,
    JS_DISMISS_START_OVERLAY,
    JS_READ_EXERCISE_STATE,
    JS_SCAN_LESSONS,
    TypewriterEngine,
)
from typewriter_bot.models import LiveStats, SettingsStore, TypingSettings


class FakeDriver:
    """Simulates edu.typewriter.at exercise DOM transitions without network traffic."""

    def __init__(self, text: str = "Hallo Welt", gated: bool = False) -> None:
        self.todo = list(text)
        self.done_count = 0
        self.gated = gated
        self.current_url = "https://edu.typewriter.at/index.php?r=typewriter/startPractise&id=12"
        self.typed_keys: list[str] = []
        self.editable_focused = False

    def get(self, url: str) -> None:
        self.current_url = url

    def quit(self) -> None:
        pass

    def receive_key(self, payload: str) -> None:
        self.typed_keys.append(payload)
        if not self.todo:
            return
        expected = self.todo[0]
        expected_key = Keys.ENTER if expected == "\n" else expected
        if payload == expected_key:
            self.todo.pop(0)
            self.done_count += 1

    def execute_script(self, script: str, *args: object) -> object:
        if script == JS_CHECK_GATE:
            return {"gated": self.gated, "title": "Typewriter", "url": self.current_url}
        if script == JS_DISMISS_START_OVERLAY:
            return False
        if script == JS_SCAN_LESSONS:
            return [
                {
                    "lesson_id": "501",
                    "number": 1,
                    "title": "Lektion 1: asdf jklö",
                    "url": "https://edu.typewriter.at/index.php?r=typewriter/startPractise&id=501",
                    "completed": True,
                },
                {
                    "lesson_id": "502",
                    "number": 2,
                    "title": "Lektion 2: Grundreihe",
                    "url": "https://edu.typewriter.at/index.php?r=typewriter/startPractise&id=502",
                    "completed": False,
                },
            ]
        if script == JS_READ_EXERCISE_STATE:
            return {
                "has_todo": True,
                "next_char": self.todo[0] if self.todo else "",
                "remaining": len(self.todo),
                "done_count": self.done_count,
                "lesson_number": 12,
                "editable_focused": self.editable_focused,
                "url": self.current_url,
            }
        return {}


def test_engine_completes_exercise_and_injects_typos() -> None:
    fake = FakeDriver(text="asdf jklö\n")
    logs: list[str] = []
    stats_log: list[LiveStats] = []

    store = SettingsStore(
        initial=TypingSettings(
            wpm=300.0,
            error_rate=25.0,
            jitter_pct=0.0,
            reaction_ms=40,
            lesson_mode="current_page",
        )
    )
    engine = TypewriterEngine(
        settings_store=store,
        on_log=logs.append,
        on_stats=stats_log.append,
        driver_factory=lambda _b, _p: fake,
        rng=random.Random(1),
    )

    with patch.object(TypewriterEngine, "_send_key", side_effect=lambda drv, ch: drv.receive_key(Keys.ENTER if ch == "\n" else ch)):
        engine._run_session()

    assert fake.todo == []
    assert stats_log[-1].state == "Finished"
    assert stats_log[-1].lessons_completed == 1
    assert stats_log[-1].chars_typed == 10
    assert stats_log[-1].errors_made >= 1


def test_engine_stops_cleanly_when_security_gate_present() -> None:
    fake = FakeDriver(text="abc", gated=True)
    logs: list[str] = []
    store = SettingsStore(initial=TypingSettings(lesson_mode="current_page"))
    engine = TypewriterEngine(
        settings_store=store,
        on_log=logs.append,
        driver_factory=lambda _b, _p: fake,
    )

    engine._run_session()
    assert fake.typed_keys == []
    assert any("Security check / CAPTCHA detected" in line for line in logs)


def test_engine_scans_lessons() -> None:
    fake = FakeDriver()
    store = SettingsStore(initial=TypingSettings())
    engine = TypewriterEngine(
        settings_store=store,
        driver_factory=lambda _b, _p: fake,
    )
    lessons = engine.scan_lessons(navigate_overview=False)
    assert len(lessons) == 2
    assert lessons[0].lesson_id == "501"
    assert lessons[0].completed is True
    assert lessons[1].number == 2
    assert lessons[1].completed is False
