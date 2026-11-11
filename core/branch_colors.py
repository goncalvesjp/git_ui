# SPDX-License-Identifier: GPL-3.0-or-later
"""Une couleur (indice de palette) par branche, partagee entre liste, badges et graphe."""
from __future__ import annotations

from typing import Dict, Iterable

from core.git_repo import Decoration, RefInfo


def branch_key(name: str, kind: str) -> str:
    """`origin/develop` partage la couleur de `develop` : on retire le nom du remote."""
    return name.split("/", 1)[1] if kind == "remote" and "/" in name else name


def assign_colors(refs: Iterable[RefInfo]) -> Dict[str, int]:
    colors: Dict[str, int] = {}
    for ref in refs:
        if ref.kind in ("local", "remote"):
            colors.setdefault(branch_key(ref.short_name, ref.kind), len(colors))
    return colors


def decoration_color(deco: Decoration, colors: Dict[str, int]):
    """Indice de palette d'une etiquette de branche, ou None (tag, HEAD, inconnue)."""
    if deco.kind not in ("local", "remote"):
        return None
    return colors.get(branch_key(deco.name, deco.kind))
