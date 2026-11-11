# SPDX-License-Identifier: GPL-3.0-or-later
"""Boite de dialogue « A propos » de l'application."""
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QMessageBox

from core.resources import resource_path

APP_NAME = "GitUI"


def get_version() -> str:
    """Version lue dans le fichier VERSION (« inconnue » s'il est absent)."""
    try:
        with open(resource_path("VERSION"), encoding="utf-8") as f:
            return f.read().strip() or "inconnue"
    except OSError:
        return "inconnue"


def about_text() -> str:
    return (
        f"<h3>{APP_NAME}</h3>"
        f"<p>Version {get_version()}</p>"
        "<p>Visualiseur de dépôts git en lecture seule : graphe des branches, "
        "détail des commits et comparaison de branches.</p>"
        "<p>© 2026 Jean-Pierre Gonçalves<br>"
        "Licence GNU GPL v3 ou ultérieure "
        '(<a href="https://www.gnu.org/licenses/gpl-3.0.html">texte</a>).</p>'
    )


def show_about(parent=None) -> None:
    box = QMessageBox(parent)
    box.setWindowTitle(f"À propos de {APP_NAME}")
    box.setText(about_text())
    pixmap = QPixmap(resource_path("assets/icon.png"))
    if not pixmap.isNull():
        box.setIconPixmap(pixmap.scaled(96, 96))
    box.exec()
