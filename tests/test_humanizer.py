"""Tests for WPM delay calculation, per-lesson scaling, and QWERTZ/QWERTY typos."""

from __future__ import annotations

import random

from typewriter_bot.humanizer import (
    QWERTY_NEIGHBORS,
    QWERTZ_NEIGHBORS,
    compute_keystroke_delay,
    pick_typo_char,
    resolve_lesson_params,
    should_inject_error,
)
from typewriter_bot.models import LevelRule, TypingSettings


def test_pick_typo_char_qwertz_vs_qwerty_and_case() -> None:
    rng = random.Random(42)
    for ch in ("a", "z", "y", "ö", "ü", "ß", "S", "T", " "):
        typo_de = pick_typo_char(ch, layout="qwertz", rng=rng)
        assert typo_de != ch
        assert len(typo_de) == 1
        if ch.isupper():
            assert typo_de.isupper()

    # On QWERTZ 'z' is next to 't' and 'u'; on QWERTY 'z' is next to 'a', 's', 'x'
    rng_de = random.Random(7)
    de_typos = {pick_typo_char("z", layout="qwertz", rng=rng_de) for _ in range(30)}
    assert de_typos.issubset(set(QWERTZ_NEIGHBORS["z"]))

    rng_en = random.Random(7)
    en_typos = {pick_typo_char("z", layout="qwerty", rng=rng_en) for _ in range(30)}
    assert en_typos.issubset(set(QWERTY_NEIGHBORS["z"]))


def test_should_inject_error_statistics() -> None:
    rng = random.Random(123)
    assert not should_inject_error(10.0, "\n", rng)
    assert not should_inject_error(0.0, "a", rng)

    trials = 4000
    hits = sum(1 for _ in range(trials) if should_inject_error(5.0, "e", rng))
    observed_pct = (hits / trials) * 100.0
    assert 3.5 <= observed_pct <= 6.5


def test_compute_keystroke_delay_scales_with_wpm() -> None:
    rng = random.Random(99)
    slow = [compute_keystroke_delay("a", "s", wpm=40.0, jitter_pct=10.0, rng=rng) for _ in range(200)]
    fast = [compute_keystroke_delay("a", "s", wpm=120.0, jitter_pct=10.0, rng=rng) for _ in range(200)]
    mean_slow = sum(slow) / len(slow)
    mean_fast = sum(fast) / len(fast)
    # 120 WPM should average ~3x shorter delay than 40 WPM
    ratio = mean_slow / mean_fast
    assert 2.6 <= ratio <= 3.4


def test_resolve_lesson_params_override() -> None:
    settings = TypingSettings(
        wpm=70.0,
        error_rate=1.2,
        level_rules=[LevelRule(start_lesson=1, end_lesson=5, wpm=45.0, error_rate=2.5)],
    )
    assert resolve_lesson_params(3, settings) == (45.0, 2.5)
    assert resolve_lesson_params(8, settings) == (70.0, 1.2)
    assert resolve_lesson_params(None, settings) == (70.0, 1.2)
