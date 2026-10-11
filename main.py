"""Point d'entree : `python main.py [chemin-du-depot]`."""
import sys

from PyQt6.QtWidgets import QApplication

from core.git_explorer import GitExplorer


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("GitUI")
    window = GitExplorer(sys.argv[1] if len(sys.argv) > 1 else None)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
