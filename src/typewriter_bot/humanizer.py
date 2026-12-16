"""Human-like timing, WPM calculation, and QWERTZ/QWERTY typo generation."""

from __future__ import annotations

import random
from typing import Final

from .models import TypingSettings

QWERTZ_NEIGHBORS: Final[dict[str, str]] = {
    "1": "2q",
    "2": "13qw",
    "3": "24we",
    "4": "35er",
    "5": "46rt",
    "6": "57tz",
    "7": "68zu",
    "8": "79ui",
    "9": "80io",
    "0": "9ßop",
    "ß": "0opü",
    "q": "12wa",
    "w": "23qeas",
    "e": "34wrsd",
    "r": "45etdf",
    "t": "56rzfg",
    "z": "67tugh",
    "u": "78zihj",
    "i": "89uojk",
    "o": "90ipklö",
    "p": "0ßoüöä",
    "ü": "ßpöä+",
    "a": "qwsy",
    "s": "weadxy",
    "d": "ersfxc",
    "f": "rtgdcv",
    "g": "tzhfvb",
    "h": "zugjbn",
    "j": "uihknm",
    "k": "iojlm,",
    "l": "opkö,.",
    "ö": "pülä.-",
    "ä": "püö-",
    "y": "asx",
    "x": "ysdc",
    "c": "xdfv",
    "v": "cfgb",
    "b": "vghn",
    "n": "bhjm",
    "m": "njk,",
    ",": "mkl.",
    ".": ",lö-",
    "-": ".ö_",
    " ": "cvbnm",
}

QWERTY_NEIGHBORS: Final[dict[str, str]] = {
    **QWERTZ_NEIGHBORS,
    "6": "57ty",
    "7": "68yu",
    "t": "56ryfg",
    "y": "67tugh",
    "u": "78yihj",
    "a": "qwsz",
    "s": "weadxz",
    "z": "asx",
    "x": "zsdc",
}

FALLBACK_POOL: Final[str] = "asdfjklöerui"


def should_inject_error(
    error_rate_pct: float,
    expected: str,
    rng: random.Random | None = None,
) -> bool:
    """Return True if an intentional typo should be injected before `expected`."""
    if error_rate_pct <= 0.0 or not expected or expected in ("\n", "\r", "\t"):
        return False
    gen = rng or random
    return gen.random() < min(error_rate_pct, 100.0) / 100.0


def pick_typo_char(
    expected: str,
    layout: str = "qwertz",
    rng: random.Random | None = None,
) -> str:
    """Choose a realistic adjacent-key typo distinct from `expected`."""
    gen = rng or random
    neighbors_map = QWERTY_NEIGHBORS if layout.lower() == "qwerty" else QWERTZ_NEIGHBORS
    lower = expected.lower()
    candidates = [ch for ch in neighbors_map.get(lower, "") if ch != lower]
    if not candidates:
        candidates = [ch for ch in FALLBACK_POOL if ch != lower]
    chosen = gen.choice(candidates)
    if expected.isupper() and chosen.isalpha():
        return chosen.upper()
    return chosen


def compute_keystroke_delay(
    expected: str,
    prev_char: str,
    wpm: float,
    jitter_pct: float = 18.0,
    rng: random.Random | None = None,
) -> float:
    """Compute human-like inter-keystroke delay in seconds (1 word = 5 chars)."""
    gen = rng or random
    clamped_wpm = max(float(wpm), 1.0)
    base_delay = 60.0 / (clamped_wpm * 5.0)

    # Small timing shifts around 1.0 for capitals, spaces, and letter pairs
    factor = 1.0
    if expected == "\n":
        factor = 1.22
    elif expected.isupper() or expected in "ÄÖÜ!\"§$%&/()=?*':;_":
        factor = 1.12
    elif prev_char in (" ", "\n"):
        factor = 1.06
    elif expected.islower() and prev_char.islower():
        factor = 0.94

    if jitter_pct > 0.0:
        sigma = (min(jitter_pct, 80.0) / 100.0) * 0.45
        noise = gen.gauss(1.0, sigma)
        factor *= max(0.30, min(2.30, noise))

    return max(0.008, base_delay * factor)


def resolve_lesson_params(
    lesson_number: int | None,
    settings: TypingSettings,
) -> tuple[float, float]:
    """Return `(wpm, error_rate)` for `lesson_number`, checking `level_rules` first."""
    if lesson_number is not None:
        for rule in settings.level_rules:
            if rule.matches(lesson_number):
                return max(1.0, float(rule.wpm)), max(0.0, float(rule.error_rate))
    return max(1.0, float(settings.wpm)), max(0.0, float(settings.error_rate))
