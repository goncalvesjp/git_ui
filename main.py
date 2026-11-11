# SPDX-License-Identifier: GPL-3.0-or-later
"""Point d'entree : `python main.py [chemin-du-depot]`."""
import sys

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from core.git_explorer import GitExplorer
from core.resources import resource_path


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("GitUI")
    app.setWindowIcon(QIcon(resource_path("assets/icon.png")))
    window = GitExplorer(sys.argv[1] if len(sys.argv) > 1 else None)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
