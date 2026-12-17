"""Data models and persistent configuration for Typewriter Bot."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import threading
from typing import Any

DEFAULT_BASE_URL = "https://edu.typewriter.at"
CONFIG_DIR = Path.home() / ".typewriter-bot"
SETTINGS_FILE = CONFIG_DIR / "settings.json"


@dataclass(slots=True)
class LevelRule:
    """Optional WPM and error-rate override for a lesson range."""

    start_lesson: int
    end_lesson: int
    wpm: float
    error_rate: float

    def matches(self, lesson_number: int) -> bool:
        low = min(self.start_lesson, self.end_lesson)
        high = max(self.start_lesson, self.end_lesson)
        return low <= lesson_number <= high


@dataclass(slots=True)
class LessonItem:
    """A discovered or user-defined Typewriter lesson."""

    lesson_id: str
    title: str
    url: str
    number: int | None = None
    completed: bool = False

    def display_label(self) -> str:
        prefix = f"Lesson {self.number}" if self.number is not None else f"ID {self.lesson_id}"
        status = " [Done]" if self.completed else ""
        title = self.title.strip()
        if title and title.lower() != prefix.lower():
            return f"{prefix}: {title}{status}"
        return f"{prefix}{status}"


@dataclass
class TypingSettings:
    """All adjustable bot and browser parameters."""

    base_url: str = DEFAULT_BASE_URL
    browser: str = "chrome"  # chrome | edge | firefox
    persist_profile: bool = True
    username: str = ""
    theme: str = "dark"  # dark | light | high_contrast

    # Typing behavior
    wpm: float = 65.0
    error_rate: float = 1.5  # percentage 0..25
    jitter_pct: float = 18.0  # percentage 0..50
    reaction_ms: int = 160  # delay after a typo before correcting/retyping
    keyboard_layout: str = "qwertz"  # qwertz | qwerty
    correction_mode: str = "auto"  # auto | retype_only | backspace

    # Lesson selection
    lesson_mode: str = "cockpit"  # cockpit | selected | id_range | url | current_page
    lesson_count: int = 1
    selected_lesson_urls: list[str] = field(default_factory=list)
    lesson_id_spec: str = ""  # e.g. "1-5, 8, 12"
    custom_url: str = ""
    auto_advance_delay: float = 1.5
    press_enter_to_start: bool = True

    # Per-level scaling rules
    level_rules: list[LevelRule] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> TypingSettings:
        rules_raw = raw.get("level_rules", [])
        rules: list[LevelRule] = []
        for item in rules_raw:
            if isinstance(item, dict):
                try:
                    rules.append(
                        LevelRule(
                            start_lesson=int(item["start_lesson"]),
                            end_lesson=int(item["end_lesson"]),
                            wpm=float(item["wpm"]),
                            error_rate=float(item["error_rate"]),
                        )
                    )
                except (KeyError, TypeError, ValueError):
                    continue

        valid_fields = {
            k: v
            for k, v in raw.items()
            if k in cls.__dataclass_fields__ and k != "level_rules"
        }
        return cls(**valid_fields, level_rules=rules)


@dataclass(slots=True)
class LiveStats:
    """Live session counters sent to the GUI."""

    state: str = "Idle"
    current_lesson: str = "-"
    chars_typed: int = 0
    errors_made: int = 0
    chars_remaining: int = 0
    chars_total: int = 0
    effective_wpm: float = 0.0
    lessons_completed: int = 0


class SettingsStore:
    """Thread-safe live settings holder + JSON disk persistence."""

    def __init__(self, initial: TypingSettings | None = None, path: Path = SETTINGS_FILE) -> None:
        self._lock = threading.RLock()
        self._path = path
        self._settings = initial or self.load(path)

    def snapshot(self) -> TypingSettings:
        with self._lock:
            return TypingSettings.from_dict(self._settings.to_dict())

    def update(self, **changes: Any) -> TypingSettings:
        with self._lock:
            for key, value in changes.items():
                if hasattr(self._settings, key):
                    setattr(self._settings, key, value)
            return TypingSettings.from_dict(self._settings.to_dict())

    def replace(self, settings: TypingSettings) -> None:
        with self._lock:
            self._settings = TypingSettings.from_dict(settings.to_dict())

    def save(self) -> None:
        snap = self.snapshot()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps(snap.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    @staticmethod
    def load(path: Path = SETTINGS_FILE) -> TypingSettings:
        if not path.exists():
            return TypingSettings()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return TypingSettings.from_dict(data)
        except (OSError, json.JSONDecodeError):
            pass
        return TypingSettings()


def parse_id_spec(spec: str) -> list[int]:
    """Parse a lesson ID specification like '1-4, 7, 10-12' into ordered unique IDs."""
    result: list[int] = []
    seen: set[int] = set()
    for part in spec.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
             pieces = token.split("-", 1)
             start_s, end_s = pieces[0].strip(), pieces[1].strip()
             if not start_s.isdigit() or not end_s.isdigit():
                 raise ValueError(f"Invalid lesson range: '{token}'")
             start_i, end_i = int(start_s), int(end_s)
             step = 1 if end_i >= start_i else -1
             for val in range(start_i, end_i + step, step):
                 if val > 0 and val not in seen:
                     seen.add(val)
                     result.append(val)
        else:
            if not token.isdigit():
                raise ValueError(f"Invalid lesson ID: '{token}'")
            val = int(token)
            if val > 0 and val not in seen:
                seen.add(val)
                result.append(val)
    return result
