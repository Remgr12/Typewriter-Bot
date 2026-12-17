# Typewriter Bot (`edu.typewriter.at`)

Typewriter Bot is a Python desktop app for automating typing lessons on [edu.typewriter.at](https://edu.typewriter.at). It uses Qt6 (`PySide6-Essentials`) with Phosphor vector icons for the window and Selenium 4 to drive Chrome, Edge, or Firefox.

When you open the browser from the app, you get a normal visible window where you can sign in through the Austrian Bildungsportal, a school Microsoft or Google account, or a regular Typewriter username and password. Keystrokes go straight to the browser session through WebDriver, so your mouse and keyboard stay free on the rest of your desktop while a lesson runs.

## What You Can Adjust

Speed is set in words per minute, with presets from 35 WPM up to 105 WPM if you want a quick starting point. You can drag the speed, mistake rate, and timing variation sliders while a lesson is already running and the next keystroke picks up the new values. Mistakes use neighboring keys on either a German/Austrian QWERTZ layout or an English QWERTY layout, pause briefly, and continue according to how the lesson handles wrong keys.

Under the **Lessons** tab you can pick how lessons are queued:

- Run a set number of unfinished lessons in a row from the overview cockpit (`index.php?r=user/overview`).
- Scan the open browser page, filter the list, and check the specific lessons you want.
- Enter lesson IDs or ranges like `500-505, 510` for `index.php?r=typewriter/startPractise&id=...`.
- Type on whatever exercise tab you already have open, or paste a single lesson link.

If you want different speeds across a course, the **Speed Rules** tab lets you set WPM and mistake rates for specific lesson numbers, or fill a gradual step-by-step ramp across a range of lessons.

The top bar has Dark, Light, and High Contrast themes (`Ctrl+T`). Every control also works from the keyboard: `F5` or `Ctrl+Enter` starts typing, `Ctrl+P` pauses or resumes, `Esc` stops, `Ctrl+B` opens the browser, `Ctrl+L` scans the current page, and `Ctrl+S` saves your settings.

## Running from Source

You need Python 3.10 or newer and Chrome, Edge, or Firefox installed on your machine.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
typewriter-bot
```

On Windows PowerShell, activate the virtual environment with `.venv\Scripts\Activate.ps1` before running `pip install -e .`.

## Portable Binaries

To build a single-file executable on your own machine:

```bash
pip install -e ".[dev]"
pyinstaller --clean --noconfirm TypewriterBot.spec
```

PyInstaller writes the binary to `dist/TypewriterBot` (`dist\TypewriterBot.exe` on Windows, plus `dist/TypewriterBot.app` on macOS) with `selenium-manager` and the Phosphor icon font bundled inside.

The GitHub Actions workflow in [.github/workflows/build.yml](.github/workflows/build.yml) runs the test suite and builds portable binaries for Windows (`x64`), macOS (`arm64`), and Linux (`x64`) on pushes, pull requests, and manual runs. Pushing a version tag like `v1.0.0` attaches all three builds to a GitHub Release.

## License and Notes

Released under the [MIT License](LICENSE). Local file locations, privacy details, and platform terms notes are in [LEGAL_NOTICE.md](LEGAL_NOTICE.md).
