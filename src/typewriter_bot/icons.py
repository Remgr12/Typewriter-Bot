"""Phosphor vector icon helpers via QtAwesome."""

from __future__ import annotations

import os

os.environ.setdefault("QT_API", "pyside6")

from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon, QPixmap
import qtawesome as qta


def ph_icon(name: str, color: str) -> QIcon:
    """Return a Phosphor vector QIcon tinted to `color`."""
    full_name = name if name.startswith("ph.") else f"ph.{name}"
    return qta.icon(full_name, color=color)


def ph_pixmap(name: str, color: str, size: int = 16) -> QPixmap:
    """Render a crisp square QPixmap from a Phosphor icon."""
    return ph_icon(name, color).pixmap(QSize(size, size))
