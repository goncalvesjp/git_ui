# SPDX-License-Identifier: GPL-3.0-or-later
"""Acces a un depot git via la CLI `git` (sous-processus, aucune dependance Python)."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

FIELD_SEP = "\x1f"
RECORD_SEP = "\x1e"

HEADS = "refs/heads/"
REMOTES = "refs/remotes/"
TAGS = "refs/tags/"


class GitError(Exception):
    """Erreur git (binaire absent, depot invalide, commande en echec)."""


@dataclass(frozen=True)
class RefInfo:
    """Une branche selectionnable. `kind` : local | remote | head (HEAD detache)."""
    full_name: str
    short_name: str
    kind: str
    is_current: bool = False


@dataclass(frozen=True)
class Decoration:
    """Etiquette affichee sur un commit. `kind` : local | remote | tag | head."""
    name: str
    kind: str
    is_current: bool = False


@dataclass(frozen=True)
class Commit:
    hash: str
    parents: Tuple[str, ...]
    author: str
    date: datetime
    subject: str
    decorations: Tuple[Decoration, ...] = ()

    @property
    def short_hash(self) -> str:
        return self.hash[:7]


@dataclass(frozen=True)
class CommitDetails:
    hash: str
    author: str
    email: str
    date: datetime
    parents: Tuple[str, ...]
    message: str
    files: Tuple[Tuple[str, str], ...]  # (statut, chemin)


def parse_decorations(raw: str) -> Tuple[Decoration, ...]:
    """Analyse `%D` produit avec `--decorate=full` (ex. « HEAD -> refs/heads/main, refs/tags/v1 »)."""
    result: List[Decoration] = []
    for part in (p.strip() for p in raw.split(",")):
        if not part:
            continue
        current = False
        if part.startswith("HEAD -> "):
            current = True
            part = part[len("HEAD -> "):]
        if part == "HEAD":
            result.append(Decoration("HEAD", "head", True))
        elif part.startswith("tag: "):
            name = part[5:]
            result.append(Decoration(name[len(TAGS):] if name.startswith(TAGS) else name, "tag"))
        elif part.startswith(HEADS):
            result.append(Decoration(part[len(HEADS):], "local", current))
        elif part.startswith(REMOTES):
            name = part[len(REMOTES):]
            if not name.endswith("/HEAD"):
                result.append(Decoration(name, "remote"))
    return tuple(result)


class GitRepository:
    def __init__(self, root: Path):
        self.root = root

    @classmethod
    def discover(cls, path: str) -> "GitRepository":
        """Retrouve la racine du depot contenant `path`."""
        out = cls._run(Path(path), ["rev-parse", "--show-toplevel"])
        return cls(Path(out.strip()))

    @property
    def name(self) -> str:
        return self.root.name

    @staticmethod
    def _run(cwd: Path, args: Sequence[str]) -> str:
        # Un cwd inexistant leve aussi FileNotFoundError : le tester avant, sinon
        # il serait pris pour l'absence du binaire git.
        if not cwd.is_dir():
            raise GitError(f"Dossier introuvable : {cwd}")
        try:
            proc = subprocess.run(
                ["git", "-c", "core.quotepath=off", *args],
                cwd=str(cwd), capture_output=True, text=True,
                encoding="utf-8", errors="replace",
            )
        except FileNotFoundError:
            raise GitError("Le programme « git » est introuvable (PATH).")
        except NotADirectoryError:
            raise GitError(f"Dossier invalide : {cwd}")
        if proc.returncode != 0:
            raise GitError(proc.stderr.strip() or f"git {' '.join(args)} a echoue")
        return proc.stdout

    def _git(self, args: Sequence[str]) -> str:
        return self._run(self.root, args)

    def list_refs(self) -> List[RefInfo]:
        """Branches locales, distantes, et HEAD s'il est detache."""
        out = self._git(["for-each-ref", "--format=%(refname)%1f%(HEAD)", "refs/heads", "refs/remotes"])
        refs: List[RefInfo] = []
        for line in out.splitlines():
            full, _, head = line.partition(FIELD_SEP)
            if full.startswith(HEADS):
                refs.append(RefInfo(full, full[len(HEADS):], "local", head.strip() == "*"))
            elif full.startswith(REMOTES) and not full.endswith("/HEAD"):
                refs.append(RefInfo(full, full[len(REMOTES):], "remote"))
        if self._is_detached():
            refs.insert(0, RefInfo("HEAD", "HEAD (détaché)", "head", True))
        return refs

    def _is_detached(self) -> bool:
        try:
            self._git(["symbolic-ref", "-q", "HEAD"])
            return False
        except GitError:
            try:
                self._git(["rev-parse", "--verify", "-q", "HEAD"])
                return True
            except GitError:
                return False  # depot vide

    def load_commits(self, ref_names: Sequence[str], limit: int = 5000) -> List[Commit]:
        """Historique des refs donnees (ordre topologique, descendants avant ancetres)."""
        if not ref_names:
            return []
        fmt = FIELD_SEP.join(["%H", "%P", "%an", "%at", "%D", "%s"]) + RECORD_SEP
        out = self._git(["log", "--topo-order", "--decorate=full", f"--max-count={limit}",
                         f"--format={fmt}", *ref_names, "--"])
        commits: List[Commit] = []
        for record in out.split(RECORD_SEP):
            record = record.strip("\n")
            if not record:
                continue
            h, parents, author, ts, deco, subject = record.split(FIELD_SEP, 5)
            commits.append(Commit(h, tuple(parents.split()), author,
                                  datetime.fromtimestamp(int(ts)), subject, parse_decorations(deco)))
        return commits

    def commit_hashes(self, ref_name: str) -> set:
        """Hash de tous les commits atteignables depuis `ref_name` (comparaison de 2 branches)."""
        return set(self._git(["rev-list", ref_name]).split())

    def commit_details(self, commit_hash: str) -> CommitDetails:
        fmt = FIELD_SEP.join(["%H", "%an", "%ae", "%at", "%P", "%B"])
        out = self._git(["show", "-s", f"--format={fmt}", commit_hash])
        h, author, email, ts, parents, message = out.split(FIELD_SEP, 5)
        parent_list = tuple(parents.split())
        # Un merge est compare a son premier parent (comme le fait l'historique lineaire).
        if parent_list:
            files_out = self._git(["diff", "--name-status", parent_list[0], h])
        else:
            files_out = self._git(["diff-tree", "--no-commit-id", "--name-status", "-r", "--root", h])
        files = []
        for line in files_out.splitlines():
            status, _, path = line.partition("\t")
            if path:
                files.append((status[:1], path.replace("\t", " → ")))
        return CommitDetails(h, author, email, datetime.fromtimestamp(int(ts)),
                             parent_list, message.strip(), tuple(files))

    def file_diff(self, commit_hash: str, path: str, parent_hash: Optional[str]) -> str:
        """Diff unifie d'un seul fichier pour ce commit (compare a `parent_hash`, ou a l'arbre
        vide si le commit n'a pas de parent — comme `commit_details` pour la liste des fichiers)."""
        if parent_hash:
            return self._git(["diff", "--no-color", parent_hash, commit_hash, "--", path])
        return self._git(["diff-tree", "--no-color", "-p", "--no-commit-id", "--root", commit_hash, "--", path])
