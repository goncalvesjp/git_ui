# SPDX-License-Identifier: GPL-3.0-or-later
"""Mode clair / sombre / systeme, independant du theme de l'OS (style Fusion force)."""
from __future__ import annotations

from typing import Optional

from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication, QStyleFactory

MODES = ("system", "light", "dark")

_native_style: Optional[str] = None  # style natif captures avant toute modification


def _dark_palette() -> QPalette:
    p = QPalette()
    window, base, alt = QColor(53, 53, 55), QColor(42, 42, 44), QColor(60, 60, 63)
    text, disabled = QColor(225, 225, 225), QColor(120, 120, 120)
    p.setColor(QPalette.ColorRole.Window, window)
    p.setColor(QPalette.ColorRole.WindowText, text)
    p.setColor(QPalette.ColorRole.Base, base)
    p.setColor(QPalette.ColorRole.AlternateBase, alt)
    p.setColor(QPalette.ColorRole.ToolTipBase, window)
    p.setColor(QPalette.ColorRole.ToolTipText, text)
    p.setColor(QPalette.ColorRole.Text, text)
    p.setColor(QPalette.ColorRole.Button, window)
    p.setColor(QPalette.ColorRole.ButtonText, text)
    p.setColor(QPalette.ColorRole.BrightText, QColor(255, 90, 90))
    p.setColor(QPalette.ColorRole.Link, QColor(110, 165, 255))
    p.setColor(QPalette.ColorRole.Highlight, QColor(55, 100, 165))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    p.setColor(QPalette.ColorRole.PlaceholderText, QColor(140, 140, 140))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, disabled)
    return p


def _light_palette() -> QPalette:
    fusion = QStyleFactory.create("Fusion")
    return fusion.standardPalette() if fusion else QPalette()


def apply_theme(mode: str) -> None:
    """Applique le mode (`system`, `light` ou `dark`) a l'application entiere."""
    global _native_style
    app = QApplication.instance()
    if app is None:
        return
    if _native_style is None:
        _native_style = app.style().objectName()

    if mode == "dark":
        style = QStyleFactory.create("Fusion")
        palette = _dark_palette()
    elif mode == "light":
        style = QStyleFactory.create("Fusion")
        palette = _light_palette()
    else:
        style = QStyleFactory.create(_native_style) or QStyleFactory.create("Fusion")
        palette = style.standardPalette()

    if style is not None:
        app.setStyle(style)
    app.setPalette(palette)
    # QApplication.setPalette() ne repeint pas toujours les fenetres deja affichees
    # (observe avec Fusion) : forcer la palette sur chaque widget existant.
    for widget in app.allWidgets():
        widget.setPalette(palette)
