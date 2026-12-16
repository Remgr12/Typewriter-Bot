"""Selenium browser session and DOM typing automation for edu.typewriter.at."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import random
import re
import threading
import time
from typing import Any
from urllib.parse import urljoin

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys

from .humanizer import (
    compute_keystroke_delay,
    pick_typo_char,
    resolve_lesson_params,
    should_inject_error,
)
from .models import CONFIG_DIR, LessonItem, LiveStats, SettingsStore, TypingSettings, parse_id_spec

LogCallback = Callable[[str], None]
StatsCallback = Callable[[LiveStats], None]

JS_CHECK_GATE = """
const bodyText = (document.body && document.body.innerText) ? document.body.innerText : "";
const hasGateWidget = Boolean(
    document.querySelector(
        "altcha-widget, .cf-turnstile, .g-recaptcha, .h-captcha, [id*='captcha' i]"
    )
);
const isSecurityInterstitial = (
    bodyText.includes("Sicherheitsprüfung") &&
    bodyText.includes("Rechenaufgabe")
);
return {
    gated: Boolean(hasGateWidget || isSecurityInterstitial),
    title: document.title || "",
    url: window.location.href || ""
};
"""

JS_FILL_LOGIN = """
const [username, password] = arguments;
const userEl = document.querySelector(
    "#LoginForm_username, input[name='LoginForm[username]'], input[name*='username' i], input[type='email']"
);
const passEl = document.querySelector(
    "#LoginForm_pw, input[name='LoginForm[pw]'], input[name*='password' i], input[type='password']"
);
if (!userEl || !passEl) {
    return { ok: false, reason: "Login fields not found on current page." };
}
function setNativeValue(el, val) {
    el.focus();
    el.value = val;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
}
setNativeValue(userEl, username);
setNativeValue(passEl, password);
const submitEl = (
    userEl.form && userEl.form.querySelector("input[name='yt0'], button[type='submit'], input[type='submit']")
) || document.querySelector("input[name='yt0'], button[type='submit'], input[type='submit']");
if (submitEl) {
    submitEl.click();
    return { ok: true, submitted: true };
}
return { ok: true, submitted: false };
"""

JS_SCAN_LESSONS = """
const results = [];
const seen = new Set();

function extractNumber(text) {
    if (!text) return null;
    const m = text.match(/(?:Lektion|Lesson|Übung|Level)\\s*:?\\s*(\\d+)/i) || text.match(/^\\s*(\\d+)\\s*[.:\\-)]/);
    return m ? parseInt(m[1], 10) : null;
}

const anchors = Array.from(document.querySelectorAll(
    "a[href*='startPractise'], a[href*='practise'], a[href*='exercise'], a.cockpitStartButton, #cockpitStartButton"
));

anchors.forEach((a, idx) => {
    const href = a.href || a.getAttribute("href") || "";
    if (!href || href.startsWith("javascript:")) return;
    if (seen.has(href)) return;
    seen.add(href);

    const idMatch = href.match(/[?&]id=(\\d+)/i);
    const lessonId = idMatch ? idMatch[1] : String(idx + 1);
    const row = a.closest("tr, li, .lesson, .level, .card, .cockpitBox, div") || a;
    const rawText = (a.innerText || a.textContent || "").trim();
    const rowText = (row.innerText || row.textContent || "").replace(/\\s+/g, " ").trim();
    const num = extractNumber(rawText) ?? extractNumber(rowText) ?? (idMatch ? parseInt(idMatch[1], 10) : null);

    let title = rawText || rowText.slice(0, 80) || `Lesson ${lessonId}`;
    if (title.length > 85) title = title.slice(0, 82) + "...";

    const cls = ((a.className || "") + " " + (row.className || "")).toLowerCase();
    const completed = (
        cls.includes("done") ||
        cls.includes("completed") ||
        cls.includes("finished") ||
        cls.includes("passed") ||
        rowText.includes("✓") ||
        rowText.includes("✔")
    );

    results.push({
        lesson_id: lessonId,
        number: num,
        title: title,
        url: href,
        completed: completed
    });
});
return results;
"""

JS_CLICK_COCKPIT_START = """
const selectors = [
    ".cockpitStartButton",
    "#cockpitStartButton",
    "#contentBody a[href*='startPractise']",
    "a[href*='startPractise']"
];
for (const sel of selectors) {
    const el = document.querySelector(sel);
    if (el) {
        el.click();
        return { ok: true, href: el.href || "" };
    }
}
return { ok: false };
"""

JS_DISMISS_START_OVERLAY = """
const modalSelectors = [
    ".ui-dialog:not([style*='display: none']) .ui-dialog-buttonset button",
    ".modal.show button.btn-primary, .modal.in button.btn-primary",
    "#startPractiseBtn, #startButton, .startPractiseButton"
];
for (const sel of modalSelectors) {
    const btn = document.querySelector(sel);
    if (btn && btn.offsetParent !== null) {
        btn.click();
        return true;
    }
}
return false;
"""

JS_READ_EXERCISE_STATE = """
function normalizeChar(raw, spanEl) {
    if (spanEl) {
        const cls = (spanEl.className || "").toLowerCase();
        if (cls.includes("enter") || cls.includes("return") || cls.includes("newline")) {
            return "\\n";
        }
        if (spanEl.querySelector && spanEl.querySelector("br")) {
            return "\\n";
        }
    }
    if (!raw) return "";
    const ch = raw[0];
    if (ch === "\\u00a0" || ch === "\\u202f" || ch === "\\u2423") return " ";
    if (ch === "↵" || ch === "⏎" || ch === "¶" || ch === "\\r" || ch === "\\n") return "\\n";
    return ch;
}

const bodyText = (document.body && document.body.innerText) ? document.body.innerText : "";
let lessonNum = null;
const lessonMatch = bodyText.match(/(?:Lektion|Lesson)\\s*:?\\s*(\\d+)/i);
if (lessonMatch) {
    lessonNum = parseInt(lessonMatch[1], 10);
} else {
    const urlMatch = window.location.href.match(/[?&]id=(\\d+)/i);
    if (urlMatch) lessonNum = parseInt(urlMatch[1], 10);
}

const remEl = document.getElementById("amountRemaining");
let remaining = null;
if (remEl) {
    const parsed = parseInt((remEl.textContent || "").trim(), 10);
    if (!Number.isNaN(parsed)) remaining = parsed;
}

const doneEl = document.getElementById("text_done_1") || document.getElementById("amountDone");
let doneCount = 0;
if (doneEl) {
    const txt = doneEl.textContent || "";
    const numParsed = parseInt(txt.trim(), 10);
    doneCount = (doneEl.id === "amountDone" && !Number.isNaN(numParsed)) ? numParsed : txt.length;
}

const todo = document.getElementById("text_todo_1");
let nextChar = "";
let hasTodo = false;

if (todo) {
    hasTodo = true;
    const firstSpan = todo.querySelector("span");
    if (firstSpan) {
        nextChar = normalizeChar(firstSpan.textContent || "", firstSpan);
    } else if (todo.textContent && todo.textContent.length > 0) {
        nextChar = normalizeChar(todo.textContent, null);
    }
    if (remaining === null) {
        remaining = (todo.textContent || "").length;
    }
} else {
    const alt = document.querySelector(".current-char, [data-current-char], .typing-char.active");
    if (alt) {
        hasTodo = true;
        const raw = alt.getAttribute("data-current-char") || alt.textContent || "";
        nextChar = normalizeChar(raw, alt);
    }
}

const active = document.activeElement;
const editableFocused = Boolean(
    active && (
        active.tagName === "INPUT" ||
        active.tagName === "TEXTAREA" ||
        active.isContentEditable
    )
);

return {
    has_todo: hasTodo,
    next_char: nextChar,
    remaining: remaining,
    done_count: doneCount,
    lesson_number: lessonNum,
    editable_focused: editableFocused,
    url: window.location.href || ""
};
"""


def create_webdriver(browser: str = "chrome", persist_profile: bool = True) -> webdriver.Remote:
    """Launch a visible browser via Selenium 4's built-in SeleniumManager."""
    choice = browser.lower().strip()
    profile_root = CONFIG_DIR / "profiles" / choice
    if persist_profile:
        profile_root.mkdir(parents=True, exist_ok=True)

    if choice == "firefox":
        ff_opts = webdriver.FirefoxOptions()
        if persist_profile:
            ff_opts.add_argument("-profile")
            ff_opts.add_argument(str(profile_root))
        return webdriver.Firefox(options=ff_opts)

    if choice == "edge":
        edge_opts = webdriver.EdgeOptions()
        edge_opts.add_experimental_option("detach", True)
        edge_opts.add_argument("--disable-notifications")
        if persist_profile:
            edge_opts.add_argument(f"--user-data-dir={profile_root}")
        return webdriver.Edge(options=edge_opts)

    chrome_opts = webdriver.ChromeOptions()
    chrome_opts.add_experimental_option("detach", True)
    chrome_opts.add_argument("--disable-notifications")
    chrome_opts.add_argument("--no-first-run")
    chrome_opts.add_argument("--no-default-browser-check")
    if persist_profile:
        chrome_opts.add_argument(f"--user-data-dir={profile_root}")
    return webdriver.Chrome(options=chrome_opts)


class TypewriterEngine:
    """Coordinates the visible Selenium session and background typing loop."""

    def __init__(
        self,
        settings_store: SettingsStore,
        on_log: LogCallback | None = None,
        on_stats: StatsCallback | None = None,
        driver_factory: Callable[[str, bool], Any] = create_webdriver,
        rng: random.Random | None = None,
    ) -> None:
        self._store = settings_store
        self._on_log = on_log or (lambda msg: None)
        self._on_stats = on_stats or (lambda st: None)
        self._driver_factory = driver_factory
        self._rng = rng or random.Random()

        self._driver_lock = threading.RLock()
        self.driver: Any | None = None

        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._worker: threading.Thread | None = None
        self._stats = LiveStats()

    # ------------------------------------------------------------------
    # Browser lifecycle & page helpers
    # ------------------------------------------------------------------

    @property
    def is_running(self) -> bool:
        return self._worker is not None and self._worker.is_alive()

    @property
    def is_paused(self) -> bool:
        return self._pause_event.is_set()

    def has_active_browser(self) -> bool:
        with self._driver_lock:
            if self.driver is None:
                return False
            try:
                _ = self.driver.current_url
                return True
            except WebDriverException:
                self.driver = None
                return False

    def ensure_browser(self, open_base_url: bool = True) -> Any:
        settings = self._store.snapshot()
        with self._driver_lock:
            if self.has_active_browser():
                return self.driver
            self._log(f"Launching {settings.browser.title()} browser...")
            self.driver = self._driver_factory(settings.browser, settings.persist_profile)
            if open_base_url:
                target = settings.base_url.rstrip("/") + "/"
                self._log(f"Opening {target}")
                self.driver.get(target)
                self._warn_if_gated()
            return self.driver

    def close_browser(self) -> None:
        self.stop()
        with self._driver_lock:
            if self.driver is not None:
                try:
                    self.driver.quit()
                except WebDriverException:
                    pass
                self.driver = None
                self._log("Browser closed.")

    def _warn_if_gated(self) -> bool:
        """Detect security check / CAPTCHA without ever attempting to bypass it."""
        if not self.has_active_browser():
            return False
        try:
            status = self.driver.execute_script(JS_CHECK_GATE) or {}
        except WebDriverException:
            return False
        if status.get("gated"):
            self._log(
                "Security check / CAPTCHA detected in browser. "
                "Please complete it directly in the visible browser window before starting."
            )
            return True
        return False

    def fill_login(self, username: str, password: str) -> bool:
        """Fill the Typewriter login form when visible on page."""
        if not username or not password:
            self._log("Enter both username and password (or sign in via Bildungsportal in the browser).")
            return False
        drv = self.ensure_browser(open_base_url=True)
        if self._warn_if_gated():
            return False
        try:
            cur = drv.current_url or ""
            if cur in ("", "about:blank", "data:,"):
                base = self._store.snapshot().base_url.rstrip("/")
                drv.get(f"{base}/index.php?r=site/index")
                if self._warn_if_gated():
                    return False
            res = drv.execute_script(JS_FILL_LOGIN, username, password) or {}
        except WebDriverException as exc:
            self._log(f"Login error: {exc}")
            return False

        if not res.get("ok"):
            self._log(res.get("reason", "Could not find login form on current page."))
            return False
        self._log("Credentials filled and login submitted.")
        return True

    def open_overview(self) -> None:
        drv = self.ensure_browser(open_base_url=False)
        base = self._store.snapshot().base_url.rstrip("/")
        overview_url = f"{base}/index.php?r=user/overview"
        self._log(f"Navigating to overview: {overview_url}")
        drv.get(overview_url)
        self._warn_if_gated()

    def scan_lessons(self, navigate_overview: bool = False) -> list[LessonItem]:
        """Scan the open browser page for Typewriter lessons."""
        drv = self.ensure_browser(open_base_url=True)
        if navigate_overview:
            self.open_overview()
        if self._warn_if_gated():
            return []
        try:
            raw_items = drv.execute_script(JS_SCAN_LESSONS) or []
        except WebDriverException as exc:
            self._log(f"Lesson scan failed: {exc}")
            return []

        base = self._store.snapshot().base_url.rstrip("/") + "/"
        lessons: list[LessonItem] = []
        for entry in raw_items:
            if not isinstance(entry, dict):
                continue
            url = urljoin(base, str(entry.get("url", "")))
            lessons.append(
                LessonItem(
                    lesson_id=str(entry.get("lesson_id", "")),
                    number=entry.get("number"),
                    title=str(entry.get("title", "Lesson")),
                    url=url,
                    completed=bool(entry.get("completed", False)),
                )
            )
        self._log(f"Scanned {len(lessons)} lesson link(s) from page.")
        return lessons

    # ------------------------------------------------------------------
    # Typing control (Start / Pause / Resume / Stop)
    # ------------------------------------------------------------------

    def start(self) -> bool:
        if self.is_running:
            if self.is_paused:
                self.resume()
            return False
        self._stop_event.clear()
        self._pause_event.clear()
        self._worker = threading.Thread(target=self._run_session, name="TypewriterWorker", daemon=True)
        self._worker.start()
        return True

    def pause(self) -> None:
        if self.is_running and not self._pause_event.is_set():
            self._pause_event.set()
            self._update_stats(state="Paused")
            self._log("Paused typing.")

    def resume(self) -> None:
        if self.is_running and self._pause_event.is_set():
            self._pause_event.clear()
            self._update_stats(state="Typing")
            self._log("Resumed typing.")

    def stop(self) -> None:
        self._stop_event.set()
        self._pause_event.clear()
        worker = self._worker
        if worker is not None and worker.is_alive() and threading.current_thread() is not worker:
            worker.join(timeout=2.5)
        self._worker = None
        self._update_stats(state="Idle")

    # ------------------------------------------------------------------
    # Session & Exercise Execution
    # ------------------------------------------------------------------

    def _build_target_queue(self, settings: TypingSettings) -> list[str | None]:
        """Build ordered target URLs (`None` = cockpit or current open page)."""
        base = settings.base_url.rstrip("/")
        mode = settings.lesson_mode

        if mode == "current_page":
            return [None]
        if mode == "url":
            url = settings.custom_url.strip()
            if not url:
                raise ValueError("Custom lesson URL is empty.")
            return [url]
        if mode == "selected":
            if not settings.selected_lesson_urls:
                raise ValueError("No lessons selected in the Lesson Selector list.")
            return list(settings.selected_lesson_urls)
        if mode == "id_range":
            ids = parse_id_spec(settings.lesson_id_spec)
            if not ids:
                raise ValueError("Enter at least one lesson ID or range (e.g. '1-5, 8').")
            return [f"{base}/index.php?r=typewriter/startPractise&id={lid}" for lid in ids]

        # Default: "cockpit" mode repeats `lesson_count` exercises from user overview
        count = max(1, int(settings.lesson_count))
        return [None] * count

    def _run_session(self) -> None:
        try:
            settings = self._store.snapshot()
            targets = self._build_target_queue(settings)
        except ValueError as exc:
            self._log(f"Configuration error: {exc}")
            self._update_stats(state="Idle")
            return

        try:
            drv = self.ensure_browser(open_base_url=False)
        except WebDriverException as exc:
            self._log(f"Failed to start browser: {exc}")
            self._update_stats(state="Idle")
            return

        self._stats = LiveStats(state="Starting")
        self._emit_stats()

        for idx, target_url in enumerate(targets):
            if self._stop_event.is_set():
                break

            live = self._store.snapshot()
            if not self._open_target_exercise(drv, live, target_url, idx):
                break

            completed = self._type_active_exercise(drv)
            if not completed or self._stop_event.is_set():
                break

            self._stats.lessons_completed += 1
            self._emit_stats()
            self._log(f"Lesson completed ({self._stats.lessons_completed}/{len(targets)}).")

            if idx + 1 < len(targets):
                delay = max(0.3, float(self._store.snapshot().auto_advance_delay))
                if not self._interruptible_sleep(delay):
                    break

        final_state = "Stopped" if self._stop_event.is_set() else "Finished"
        self._update_stats(state=final_state)
        self._log(f"Session {final_state.lower()}.")

    def _open_target_exercise(
        self,
        drv: Any,
        settings: TypingSettings,
        target_url: str | None,
        index: int,
    ) -> bool:
        if self._warn_if_gated():
            return False

        try:
            if settings.lesson_mode == "current_page":
                self._log("Using currently open browser page.")
            elif target_url is not None:
                self._log(f"Opening lesson ({index + 1}): {target_url}")
                drv.get(target_url)
            else:
                # Cockpit mode: click next lesson from overview (unless already on an active exercise on idx 0)
                state = drv.execute_script(JS_READ_EXERCISE_STATE) or {}
                if index > 0 or not state.get("has_todo"):
                    base = settings.base_url.rstrip("/")
                    overview = f"{base}/index.php?r=user/overview"
                    if "r=user/overview" not in (drv.current_url or ""):
                        drv.get(overview)
                        if not self._interruptible_sleep(0.8):
                            return False
                    if self._warn_if_gated():
                        return False
                    clicked = drv.execute_script(JS_CLICK_COCKPIT_START) or {}
                    if not clicked.get("ok"):
                        self._log(
                            "Could not find cockpit start button on overview. "
                            "Make sure you are logged in or open an exercise first."
                        )
                        return False
                    self._log("Started next lesson from overview cockpit.")
        except WebDriverException as exc:
            self._log(f"Navigation failed: {exc}")
            return False

        if not self._interruptible_sleep(0.6):
            return False
        if self._warn_if_gated():
            return False

        # Wait up to 8 seconds for exercise container `#text_todo_1` to appear
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline and not self._stop_event.is_set():
            try:
                drv.execute_script(JS_DISMISS_START_OVERLAY)
                state = drv.execute_script(JS_READ_EXERCISE_STATE) or {}
            except WebDriverException as exc:
                self._log(f"Browser read error: {exc}")
                return False

            if state.get("has_todo") and (state.get("next_char") or state.get("remaining") == 0):
                return True

            if not self._interruptible_sleep(0.25):
                return False

        self._log("Timed out waiting for exercise text (#text_todo_1) on page.")
        return False

    def _type_active_exercise(self, drv: Any) -> bool:
        self._update_stats(state="Typing")
        exercise_start = time.perf_counter()
        paused_accum = 0.0
        exercise_chars = 0
        prev_char = ""
        empty_polls = 0
        initial_total: int | None = None
        last_remaining: int | None = None
        stalled_attempts = 0

        while not self._stop_event.is_set():
            if self._pause_event.is_set():
                p0 = time.perf_counter()
                while self._pause_event.is_set() and not self._stop_event.is_set():
                    time.sleep(0.04)
                paused_accum += time.perf_counter() - p0
                if self._stop_event.is_set():
                    return False

            t0 = time.perf_counter()
            try:
                state = drv.execute_script(JS_READ_EXERCISE_STATE) or {}
            except WebDriverException as exc:
                self._log(f"WebDriver error while typing: {exc}")
                return False

            lesson_num = state.get("lesson_number")
            lesson_label = f"Lesson {lesson_num}" if lesson_num is not None else "Active Exercise"
            remaining = state.get("remaining")
            done_count = int(state.get("done_count") or 0)
            next_char: str = state.get("next_char") or ""

            if remaining is not None:
                if initial_total is None or (done_count + remaining) > initial_total:
                    initial_total = done_count + int(remaining)
                if remaining <= 0 and exercise_chars > 0:
                    self._update_stats(
                        current_lesson=lesson_label,
                        chars_remaining=0,
                        chars_total=initial_total or exercise_chars,
                    )
                    return True
                if last_remaining is not None and int(remaining) == last_remaining:
                    stalled_attempts += 1
                    if stalled_attempts == 2 and self._store.snapshot().press_enter_to_start:
                        drv.execute_script(JS_DISMISS_START_OVERLAY)
                        self._send_key(drv, "\n")
                else:
                    stalled_attempts = 0
                last_remaining = int(remaining)

            if not state.get("has_todo") or not next_char:
                if exercise_chars > 0:
                    empty_polls += 1
                    if empty_polls >= 4:
                        self._update_stats(chars_remaining=0)
                        return True
                    if not self._interruptible_sleep(0.12):
                        return False
                    continue

                # Exercise hasn't started accepting characters yet; nudge with Enter once
                if empty_polls == 1 and self._store.snapshot().press_enter_to_start:
                    self._send_key(drv, "\n")
                empty_polls += 1
                if empty_polls > 25:
                    self._log("No characters left to type or exercise inactive.")
                    return False
                if not self._interruptible_sleep(0.15):
                    return False
                continue

            empty_polls = 0
            live = self._store.snapshot()
            target_wpm, target_err = resolve_lesson_params(lesson_num, live)

            # Optional realistic typo injection
            if should_inject_error(target_err, next_char, self._rng):
                wrong_char = pick_typo_char(next_char, live.keyboard_layout, self._rng)
                self._send_key(drv, wrong_char)
                self._stats.errors_made += 1

                reaction_s = max(0.04, (live.reaction_ms / 1000.0) * self._rng.uniform(0.8, 1.25))
                if not self._interruptible_sleep(reaction_s):
                    return False

                need_bs = live.correction_mode == "backspace" or (
                    live.correction_mode == "auto" and bool(state.get("editable_focused"))
                )
                if need_bs:
                    self._send_key(drv, "\b")
                    if not self._interruptible_sleep(0.05):
                        return False

            # Send the expected character
            self._send_key(drv, next_char)
            exercise_chars += 1
            self._stats.chars_typed += 1

            active_elapsed = max(0.05, (time.perf_counter() - exercise_start) - paused_accum)
            eff_wpm = (exercise_chars / 5.0) / (active_elapsed / 60.0)
            rem_val = max(0, (int(remaining) - 1)) if remaining is not None else 0
            tot_val = initial_total if initial_total is not None else (exercise_chars + rem_val)

            self._update_stats(
                current_lesson=lesson_label,
                chars_remaining=rem_val,
                chars_total=tot_val,
                effective_wpm=round(eff_wpm, 1),
            )

            delay = compute_keystroke_delay(
                expected=next_char,
                prev_char=prev_char,
                wpm=target_wpm,
                jitter_pct=live.jitter_pct,
                rng=self._rng,
            )
            prev_char = next_char
            spent = time.perf_counter() - t0
            wait_s = max(0.0, delay - spent)
            if not self._interruptible_sleep(wait_s):
                return False

        return False

    @staticmethod
    def _send_key(drv: Any, ch: str) -> None:
        if ch == "\n":
            payload = Keys.ENTER
        elif ch == "\b":
            payload = Keys.BACKSPACE
        else:
            payload = ch
        ActionChains(drv).send_keys(payload).perform()

    def _interruptible_sleep(self, seconds: float) -> bool:
        """Sleep in short slices; returns False if stop was requested."""
        if seconds <= 0.0:
            return not self._stop_event.is_set()
        end = time.perf_counter() + seconds
        while not self._stop_event.is_set():
            now = time.perf_counter()
            if now >= end:
                return True
            time.sleep(min(0.02, end - now))
        return False

    def _log(self, message: str) -> None:
        ts = time.strftime("%H:%M:%S")
        self._on_log(f"[{ts}] {message}")

    def _update_stats(self, **updates: Any) -> None:
        for k, v in updates.items():
            if hasattr(self._stats, k):
                setattr(self._stats, k, v)
        self._emit_stats()

    def _emit_stats(self) -> None:
        snap = LiveStats(
            state=self._stats.state,
            current_lesson=self._stats.current_lesson,
            chars_typed=self._stats.chars_typed,
            errors_made=self._stats.errors_made,
            chars_remaining=self._stats.chars_remaining,
            chars_total=self._stats.chars_total,
            effective_wpm=self._stats.effective_wpm,
            lessons_completed=self._stats.lessons_completed,
        )
        self._on_stats(snap)
