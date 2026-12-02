# GitUI

<img src="assets/icon.png" alt="Icône GitUI" width="96" align="right">

Visualiseur de dépôts git en **PyQt6** (lecture seule) : graphe des branches, détail des commits au clic,
et filtre de branches par cases à cocher.

## Fonctionnalités

- **Graphe des branches** : lignes colorées, merges en cercles creux, pastilles de noms courts
  (locale, distante, tag, HEAD détaché). La branche courante est marquée `●`.
- **Une couleur par branche**, identique dans la liste, les pastilles et les traits du graphe ;
  `origin/x` reprend la couleur de `x`.
- **Détail d'un commit** (clic ou flèches) : hash complet, auteur, date, parents cliquables, message
  complet, fichiers modifiés.
- **Filtre de branches** : une case par branche, une case par groupe (locales / distantes) et
  « Toutes les branches » (état partiel si la sélection est mixte).
  Un commit reste affiché tant qu'une autre branche cochée l'atteint : pour masquer `develop`, décochez
  aussi `origin/develop`.
- **Colonnes redimensionnables** : Description, Auteur, Date, Commit (séparateurs de l'en-tête).
- Clavier : ↑ ↓ Page↑ Page↓ Début Fin pour naviguer, `F5` pour actualiser, `Ctrl+O` pour ouvrir un dépôt.

Limites : les 5000 commits les plus récents sont chargés (`COMMIT_LIMIT` dans `core/git_explorer.py`),
aucune action d'écriture (checkout, merge, fetch…), largeurs de colonnes non mémorisées.

## Prérequis

- Python 3.9+
- Le programme `git` dans le `PATH` (appelé en sous-processus, aucune bibliothèque git Python)
- `make`

## Utilisation

```bash
make run
```

`make run` crée le venv au besoin et ouvre le dernier dépôt utilisé (ou le dossier courant s'il en est un).
Pour ouvrir un dépôt précis :

```bash
.venv/bin/python main.py /chemin/vers/le/depot
```

## Commandes `make`

| Commande | Rôle |
|---|---|
| `make venv` | crée `.venv` (PyQt6, pytest, pytest-qt, pyinstaller) |
| `make ui` | régénère `gui/ui_*.py` depuis `ui/*.ui` |
| `make test` | lance les tests (Qt hors écran) |
| `make run` | lance l'application |
| `make macos` | construit `dist/macos/GitUI.app` |
| `make linux-oci` | construit `dist/linux/git-ui` via `container` (cross-build depuis macOS) |
| `make linux` | construit sur une machine Linux (natif) |
| `make dist` | macOS + Linux, puis archives dans `dist/` |
| `make clean` | supprime `build/`, `dist/` et les venv |

## Structure

```
main.py                 point d'entrée
ui/main_window.ui       fenêtre (Qt Designer)  →  gui/ui_main_window.py (généré, ne pas éditer)
core/git_repo.py        accès à git (refs, log, détail d'un commit)
core/graph_layout.py    calcul des voies du graphe (sans Qt)
core/graph_view.py      vue des commits dessinée à la main + en-tête de colonnes
core/branch_colors.py   couleur par branche
core/git_explorer.py    fenêtre principale
assets/                 icône (icon.png, icon.icns)
tools/make_icon.py      génère l'icône
packaging/              specs PyInstaller et Dockerfile Linux
tests/                  pytest
```

Pour modifier l'interface, éditez `ui/main_window.ui` (Qt Designer) puis lancez `make ui`.
Pour régénérer l'icône : `.venv/bin/python tools/make_icon.py`.
Détails de conception : voir [CLAUDE.md](CLAUDE.md).

## Licence

© 2026 Jean-Pierre Gonçalves. Ce programme est un logiciel libre, distribué
sous licence [GNU GPL v3 ou ultérieure](LICENSE) (`GPL-3.0-or-later`). Il
utilise PyQt6, lui-même sous GPL v3.
