"""Fenetre principale : branches a cocher, graphe des commits, detail du commit."""
from __future__ import annotations

import html
from typing import List, Optional

from PyQt6.QtCore import QSettings, Qt, QTimer, QUrl
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QFileDialog, QMainWindow, QMessageBox, QTreeWidgetItem

from core.git_repo import Commit, GitError, GitRepository, RefInfo
from core.graph_view import BADGE_COLORS, CommitGraphView
from gui.ui_main_window import Ui_MainWindow

COMMIT_LIMIT = 5000
REF_ROLE = Qt.ItemDataRole.UserRole
STATUS_LABELS = {"A": "ajouté", "M": "modifié", "D": "supprimé", "R": "renommé", "C": "copié", "T": "type"}


class GitExplorer(QMainWindow, Ui_MainWindow):
    def __init__(self, repo_path: Optional[str] = None):
        super().__init__()
        self.setupUi(self)
        self.repo: Optional[GitRepository] = None
        self._loading_tree = False
        self._settings = QSettings("GitUI", "GitUI")

        self.graph = CommitGraphView()
        self.graph_layout.addWidget(self.graph)
        self.main_splitter.setSizes([260, 1020])
        self.main_splitter.setStretchFactor(1, 1)
        self.right_splitter.setSizes([520, 280])
        self.right_splitter.setStretchFactor(0, 1)

        # Rechargement groupe : cocher un groupe modifie plusieurs items d'un coup.
        self._reload_timer = QTimer(self, singleShot=True, interval=30)
        self._reload_timer.timeout.connect(self.reload_commits)

        self.action_open.triggered.connect(self.choose_repository)
        self.action_refresh.triggered.connect(self.refresh)
        self.action_quit.triggered.connect(self.close)
        self.all_branches_check.clicked.connect(self._on_all_clicked)
        self.branch_tree.itemChanged.connect(self._on_item_changed)
        self.graph.commitSelected.connect(self._show_details)
        self.detail_view.anchorClicked.connect(self._on_anchor)

        path = repo_path or self._settings.value("last_repo", ".", type=str)
        if not self.open_repository(path) and repo_path is None:
            self.graph.empty_message = "Fichier ▸ Ouvrir un dépôt… (Ctrl+O)"

    # -- depot ---------------------------------------------------------------
    def choose_repository(self) -> None:
        start = str(self.repo.root) if self.repo else "."
        path = QFileDialog.getExistingDirectory(self, "Ouvrir un dépôt git", start)
        if path:
            self.open_repository(path)

    def open_repository(self, path: str) -> bool:
        try:
            repo = GitRepository.discover(path)
        except GitError as exc:
            self.statusbar.showMessage(f"Pas de dépôt git : {exc}", 8000)
            if self.repo is not None or path != ".":
                QMessageBox.warning(self, "GitUI", str(exc))
            return False
        self.repo = repo
        self._settings.setValue("last_repo", str(repo.root))
        self.setWindowTitle(f"GitUI — {repo.name}")
        self.refresh()
        return True

    def refresh(self) -> None:
        if self.repo is None:
            return
        previously = self._checked_refs() if self.branch_tree.topLevelItemCount() else None
        try:
            refs = self.repo.list_refs()
        except GitError as exc:
            QMessageBox.warning(self, "GitUI", str(exc))
            return
        self._fill_tree(refs, previously)
        self.reload_commits()

    # -- arbre des branches --------------------------------------------------
    def _fill_tree(self, refs: List[RefInfo], previously: Optional[List[str]]) -> None:
        self._loading_tree = True
        self.branch_tree.clear()
        groups = [("local", "Branches locales"), ("remote", "Branches distantes"), ("head", "")]
        for kind, title in groups:
            members = [r for r in refs if r.kind == kind]
            if not members:
                continue
            parent = self.branch_tree.invisibleRootItem()
            if kind != "head":
                parent = QTreeWidgetItem([title])
                parent.setFlags(parent.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsAutoTristate)
                self.branch_tree.addTopLevelItem(parent)
            for ref in members:
                item = QTreeWidgetItem([ref.short_name])
                item.setFlags((item.flags() | Qt.ItemFlag.ItemIsUserCheckable) & ~Qt.ItemFlag.ItemIsAutoTristate)
                checked = previously is None or ref.full_name in previously
                item.setCheckState(0, Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
                item.setData(0, REF_ROLE, ref.full_name)
                item.setToolTip(0, ref.full_name)
                if ref.is_current:
                    font = QFont(item.font(0))
                    font.setBold(True)
                    item.setFont(0, font)
                if parent is self.branch_tree.invisibleRootItem():
                    self.branch_tree.addTopLevelItem(item)
                else:
                    parent.addChild(item)
            parent.setExpanded(True)
        self._loading_tree = False
        self._sync_all_check()

    def _leaf_items(self) -> List[QTreeWidgetItem]:
        items: List[QTreeWidgetItem] = []
        for i in range(self.branch_tree.topLevelItemCount()):
            top = self.branch_tree.topLevelItem(i)
            if top.data(0, REF_ROLE):
                items.append(top)
            items.extend(top.child(j) for j in range(top.childCount()))
        return items

    def _checked_refs(self) -> List[str]:
        return [it.data(0, REF_ROLE) for it in self._leaf_items()
                if it.checkState(0) == Qt.CheckState.Checked]

    def _sync_all_check(self) -> None:
        total, checked = len(self._leaf_items()), len(self._checked_refs())
        state = (Qt.CheckState.Unchecked if checked == 0 else
                 Qt.CheckState.Checked if checked == total else Qt.CheckState.PartiallyChecked)
        self.all_branches_check.setCheckState(state)

    def _on_all_clicked(self, checked: bool) -> None:
        self._loading_tree = True
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for i in range(self.branch_tree.topLevelItemCount()):
            self.branch_tree.topLevelItem(i).setCheckState(0, state)
        self._loading_tree = False
        self._sync_all_check()
        self.reload_commits()

    def _on_item_changed(self, *_args) -> None:
        if self._loading_tree:
            return
        self._sync_all_check()
        self._reload_timer.start()

    # -- commits -------------------------------------------------------------
    def reload_commits(self) -> None:
        if self.repo is None:
            return
        refs = self._checked_refs()
        keep = self.graph.selected_commit()
        try:
            commits = self.repo.load_commits(refs, COMMIT_LIMIT)
        except GitError as exc:
            QMessageBox.warning(self, "GitUI", str(exc))
            return
        self.graph.empty_message = ("Aucune branche sélectionnée" if not refs else "Aucun commit")
        self.graph.set_commits(commits)
        if keep is not None:
            self.graph.select_hash(keep.hash)
        note = f" (limité aux {COMMIT_LIMIT} plus récents)" if len(commits) >= COMMIT_LIMIT else ""
        self.statusbar.showMessage(f"{len(commits)} commits{note} — {len(refs)} branche(s) sélectionnée(s)")

    def _show_details(self, commit: Optional[Commit]) -> None:
        if commit is None or self.repo is None:
            self.detail_view.clear()
            return
        try:
            d = self.repo.commit_details(commit.hash)
        except GitError as exc:
            self.detail_view.setPlainText(str(exc))
            return
        e = html.escape
        badges = " ".join(
            f'<span style="background:{BADGE_COLORS.get(b.kind, "#666")};color:white;">&nbsp;{e(b.name)}&nbsp;</span>'
            for b in commit.decorations)
        parents = ", ".join(f'<a href="commit:{p}">{p[:7]}</a>' for p in d.parents) or "—"
        files = "".join(
            f"<li><b>{e(s)}</b> {e(path)} <i>({STATUS_LABELS.get(s, s)})</i></li>" for s, path in d.files[:300])
        more = f"<p>… {len(d.files) - 300} fichiers de plus</p>" if len(d.files) > 300 else ""
        self.detail_view.setHtml(
            f"<p>{badges}</p>"
            f"<p><b>Commit</b> <code>{d.hash}</code><br>"
            f"<b>Auteur</b> {e(d.author)} &lt;{e(d.email)}&gt;<br>"
            f"<b>Date</b> {d.date:%Y-%m-%d %H:%M:%S}<br>"
            f"<b>Parents</b> {parents}</p>"
            f"<pre style='font-size:13px'>{e(d.message)}</pre>"
            f"<p><b>{len(d.files)} fichier(s) modifié(s)</b></p><ul>{files}</ul>{more}")

    def _on_anchor(self, url: QUrl) -> None:
        if url.scheme() == "commit":
            if not self.graph.select_hash(url.path()):
                self.statusbar.showMessage("Ce commit n'est pas dans les branches sélectionnées.", 5000)
