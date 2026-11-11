# SPDX-License-Identifier: GPL-3.0-or-later
"""Calcul des voies (« lanes ») du graphe de commits, sans aucune dependance Qt."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, List, Optional, Sequence, Tuple

from core.git_repo import Commit

Segment = Tuple[int, int]  # (voie, couleur)


@dataclass
class GraphRow:
    lane: int                 # voie du noeud
    color: int
    top: List[Segment] = field(default_factory=list)      # du haut de la ligne vers le noeud
    through: List[Segment] = field(default_factory=list)  # voies qui traversent la ligne
    bottom: List[Segment] = field(default_factory=list)   # du noeud vers le bas (un par parent)
    is_merge: bool = False


def _find(lanes: list, commit_hash: str) -> Optional[int]:
    for i, entry in enumerate(lanes):
        if entry is not None and entry[0] == commit_hash:
            return i
    return None


def _free(lanes: list) -> int:
    for i, entry in enumerate(lanes):
        if entry is None:
            return i
    lanes.append(None)
    return len(lanes) - 1


def compute_graph(commits: Sequence[Commit],
                  tip_color: Optional[Callable[[Commit], Optional[int]]] = None,
                  commit_color: Optional[Callable[[str], int]] = None) -> Tuple[List[GraphRow], int]:
    """Retourne une ligne de graphe par commit et le nombre maximal de voies.

    Les commits doivent etre en ordre topologique (descendants d'abord), ce que
    garantit `git log --topo-order`. Une voie « attend » le hash de son prochain commit.
    `tip_color` donne la couleur d'une voie qui demarre sur un commit portant une branche.

    `commit_color` (hash -> couleur), s'il est fourni, prend le pas sur `tip_color` et
    remplace la propagation de couleur par voie : chaque segment est colore d'apres le
    commit qu'il relie plutot que d'apres l'origine de sa voie (mode comparaison de
    deux branches, ou chaque commit a une couleur fixe selon son appartenance).
    """
    lanes: list = []  # None | (hash attendu, couleur)
    next_color = 0
    rows: List[GraphRow] = []
    max_lanes = 1

    def color_of(commit_hash: str, fallback: int) -> int:
        return commit_color(commit_hash) if commit_color else fallback

    for commit in commits:
        matches = [i for i, e in enumerate(lanes) if e is not None and e[0] == commit.hash]
        if matches:
            lane = matches[0]
            color = color_of(commit.hash, lanes[lane][1])
        elif commit_color:
            lane = _free(lanes)
            color = commit_color(commit.hash)
        else:
            lane = _free(lanes)
            color = tip_color(commit) if tip_color else None
            if color is None:
                color = next_color
                next_color += 1

        row = GraphRow(lane, color, is_merge=len(commit.parents) > 1)
        row.top = [(i, color_of(commit.hash, lanes[i][1])) for i in matches]
        row.through = [(i, color_of(e[0], e[1])) for i, e in enumerate(lanes) if e is not None and i not in matches]
        max_lanes = max(max_lanes, len(lanes), lane + 1)
        for i in matches:
            lanes[i] = None

        for n, parent in enumerate(commit.parents):
            existing = _find(lanes, parent)
            if existing is not None:
                row.bottom.append((existing, color_of(parent, lanes[existing][1])))
            elif n == 0:
                lanes[lane] = (parent, color)
                row.bottom.append((lane, color_of(parent, color)))
            else:
                slot = _free(lanes)
                new_color = commit_color(parent) if commit_color else next_color
                if not commit_color:
                    next_color += 1
                lanes[slot] = (parent, new_color)
                row.bottom.append((slot, new_color))

        while lanes and lanes[-1] is None:
            lanes.pop()
        max_lanes = max(max_lanes, len(lanes))
        rows.append(row)

    return rows, max_lanes
