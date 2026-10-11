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
                  tip_color: Optional[Callable[[Commit], Optional[int]]] = None) -> Tuple[List[GraphRow], int]:
    """Retourne une ligne de graphe par commit et le nombre maximal de voies.

    Les commits doivent etre en ordre topologique (descendants d'abord), ce que
    garantit `git log --topo-order`. Une voie « attend » le hash de son prochain commit.
    `tip_color` donne la couleur d'une voie qui demarre sur un commit portant une branche.
    """
    lanes: list = []  # None | (hash attendu, couleur)
    next_color = 0
    rows: List[GraphRow] = []
    max_lanes = 1

    for commit in commits:
        matches = [i for i, e in enumerate(lanes) if e is not None and e[0] == commit.hash]
        if matches:
            lane = matches[0]
            color = lanes[lane][1]
        else:
            lane = _free(lanes)
            color = tip_color(commit) if tip_color else None
            if color is None:
                color = next_color
                next_color += 1

        row = GraphRow(lane, color, is_merge=len(commit.parents) > 1)
        row.top = [(i, lanes[i][1]) for i in matches]
        row.through = [(i, e[1]) for i, e in enumerate(lanes) if e is not None and i not in matches]
        max_lanes = max(max_lanes, len(lanes), lane + 1)
        for i in matches:
            lanes[i] = None

        for n, parent in enumerate(commit.parents):
            existing = _find(lanes, parent)
            if existing is not None:
                row.bottom.append((existing, lanes[existing][1]))
            elif n == 0:
                lanes[lane] = (parent, color)
                row.bottom.append((lane, color))
            else:
                slot = _free(lanes)
                lanes[slot] = (parent, next_color)
                row.bottom.append((slot, next_color))
                next_color += 1

        while lanes and lanes[-1] is None:
            lanes.pop()
        max_lanes = max(max_lanes, len(lanes))
        rows.append(row)

    return rows, max_lanes
