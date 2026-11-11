# SPDX-License-Identifier: GPL-3.0-or-later
"""Petit carre de couleur cliquable : ouvre un selecteur et notifie le choix."""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QColorDialog, QToolButton, QWidget

SIZE = 14


class ColorSwatch(QToolButton):
    """Un clic ouvre un `QColorDialog` ; `colorChosen` est emis si l'utilisateur valide."""

    colorChosen = pyqtSignal(QColor)

    def __init__(self, color: QColor, parent: QWidget = None):
        super().__init__(parent)
        self.setAutoRaise(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Choisir une couleur…")
        self.setFixedSize(SIZE, SIZE)
        self.set_color(color)
        self.clicked.connect(self._pick)

    def set_color(self, color: QColor) -> None:
        self._color = QColor(color)
        self.setStyleSheet(
            f"QToolButton {{ background: {self._color.name()}; border: 1px solid palette(mid); "
            "border-radius: 3px; }")

    def _pick(self) -> None:
        color = QColorDialog.getColor(self._color, self, "Couleur de la branche")
        if color.isValid():
            self.set_color(color)
            self.colorChosen.emit(color)
