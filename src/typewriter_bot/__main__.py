"""CLI and portable binary entrypoint for Typewriter Bot."""

from __future__ import annotations

import argparse
import os
import sys

os.environ.setdefault("QT_API", "pyside6")

from . import __version__


def run_self_test() -> int:
    """Check Qt6 widgets, Phosphor icons, and Selenium Manager inside CI builds."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtWidgets import QApplication
    from selenium.webdriver.common.selenium_manager import SeleniumManager

    from .gui import MainWindow
    from .icons import ph_pixmap
    from .models import SettingsStore, TypingSettings

    sm_bin = SeleniumManager._get_binary()
    if not sm_bin.is_file():
        if sys.stderr is not None:
            print(f"SELF-TEST FAILED: Selenium Manager missing at {sm_bin}", file=sys.stderr)
        return 1

    app = QApplication.instance() or QApplication([])
    px = ph_pixmap("ph.keyboard", "#ffffff", 20)
    if px.isNull():
        if sys.stderr is not None:
            print("SELF-TEST FAILED: Phosphor icon pack failed to render", file=sys.stderr)
        return 1

    store = SettingsStore(initial=TypingSettings())
    win = MainWindow(store=store)
    win.show()
    app.processEvents()
    win.close()
    if sys.stdout is not None:
        print(f"TypewriterBot v{__version__} self-test OK (selenium-manager: {sm_bin})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Typewriter Bot for edu.typewriter.at")
    parser.add_argument("--version", action="store_true", help="Print version and exit")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run headless GUI, icon pack, and Selenium Manager checks and exit",
    )
    args = parser.parse_args(argv)

    if args.version:
        if sys.stdout is not None:
            print(f"TypewriterBot {__version__}")
        return 0

    if args.self_test:
        return run_self_test()

    from .gui import launch_gui

    return launch_gui()


if __name__ == "__main__":
    raise SystemExit(main())
