# SPDX-License-Identifier: GPL-3.0-or-later
"""Fenetre principale : branches a cocher, graphe des commits, detail du commit."""
from __future__ import annotations

import html
import json
import os
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote, unquote

from PyQt6.QtCore import QSettings, Qt, QTimer, QUrl
from PyQt6.QtGui import QAction, QActionGroup, QColor, QFont
from PyQt6.QtWidgets import QFileDialog, QHBoxLayout, QMainWindow, QCheckBox, QMessageBox, QTreeWidgetItem, QWidget

from core.about import show_about
from core.git_repo import Commit, GitError, GitRepository, RefInfo
from core.branch_colors import assign_colors, branch_key
from core.color_swatch import ColorSwatch
from core.graph_view import (BADGE_COLORS, COMPARE_A_COLOR, COMPARE_B_COLOR, COMPARE_COMMON_COLOR,
                             CommitGraphView, lane_color)
from core.theme import apply_theme
from gui.ui_main_window import Ui_MainWindow

COMMIT_LIMIT = 5000
DIFF_LINE_LIMIT = 2000
STATUS_LABELS = {"A": "ajouté", "M": "modifié", "D": "supprimé", "R": "renommé", "C": "copié", "T": "type"}


def _diff_line_html(line: str) -> str:
    escaped = html.escape(line)
    if line.startswith("+") and not line.startswith("+++"):
        return f'<span style="color:#2fa84f">{escaped}</span>'
    if line.startswith("-") and not line.startswith("---"):
        return f'<span style="color:#d1453b">{escaped}</span>'
    if line.startswith("@@"):
        return f'<span style="color:#4e9af1">{escaped}</span>'
    return escaped


class GitExplorer(QMainWindow, Ui_MainWindow):
    def __init__(self, repo_path: Optional[str] = None):
        super().__init__()
        self.setupUi(self)
        self.repo: Optional[GitRepository] = None
        self._loading_tree = False
        self._group_boxes: List[tuple] = []
        self._branch_boxes: List[QCheckBox] = []
        self._branch_colors: dict = {}
        self._color_table: Dict[int, QColor] = {}
        self._swatches: List[Tuple[str, ColorSwatch]] = []
        self._settings = QSettings("GitUI", "GitUI")
        self._custom_colors: Dict[str, QColor] = self._load_custom_colors()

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
        self.action_about.setMenuRole(QAction.MenuRole.AboutRole)
        self.action_about.triggered.connect(lambda: show_about(self))
        self.all_branches_check.clicked.connect(self._on_all_clicked)
        self.branch_tree.itemChanged.connect(self._on_item_changed)
        self.compare_box.toggled.connect(self._on_compare_toggled)
        self.compare_a_combo.currentIndexChanged.connect(self._on_item_changed)
        self.compare_b_combo.currentIndexChanged.connect(self._on_item_changed)
        self.graph.commitSelected.connect(self._show_details)
        self.detail_view.anchorClicked.connect(self._on_anchor)

        self._theme_actions = {"system": self.action_theme_system, "light": self.action_theme_light,
                               "dark": self.action_theme_dark}
        self._theme_group = QActionGroup(self)
        self._theme_group.setExclusive(True)
        for mode, action in self._theme_actions.items():
            self._theme_group.addAction(action)
            action.triggered.connect(lambda _checked, m=mode: self._set_theme(m))
        theme_mode = self._settings.value("theme", "system", type=str)
        self._theme_actions.get(theme_mode, self.action_theme_system).setChecked(True)
        apply_theme(theme_mode)

        path = repo_path
        if path is None:
            path = self._settings.value("last_repo", ".", type=str)
            if not os.path.isdir(path):
                # Dernier depot deplace ou supprime : l'oublier, sans boite d'erreur au demarrage.
                self._settings.remove("last_repo")
                path = "."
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
        previously = self._checked_refs() if self._branch_boxes else None
        try:
            refs = self.repo.list_refs()
        except GitError as exc:
            QMessageBox.warning(self, "GitUI", str(exc))
            return
        self._fill_tree(refs, previously)
        self._fill_compare_combos(refs)
        self.reload_commits()

    # -- arbre des branches --------------------------------------------------
    # De vraies QCheckBox (setItemWidget) plutot que les indicateurs de case de
    # QTreeWidget : ces derniers ne s'affichent pas avec le style natif de macOS.
    def _fill_tree(self, refs: List[RefInfo], previously: Optional[List[str]]) -> None:
        self._loading_tree = True
        self._branch_colors = assign_colors(refs)
        self._rebuild_color_table()
        self._group_boxes: List[tuple] = []  # (case du groupe, [cases des branches])
        self._branch_boxes: List[QCheckBox] = []
        self._swatches = []
        self.branch_tree.clear()
        groups = [("local", "Branches locales"), ("remote", "Branches distantes"), ("head", "")]
        for kind, title in groups:
            members = [r for r in refs if r.kind == kind]
            if not members:
                continue
            parent = None
            group_box = None
            if kind != "head":
                parent = QTreeWidgetItem()
                self.branch_tree.addTopLevelItem(parent)
                group_box = QCheckBox(title)
                self.branch_tree.setItemWidget(parent, 0, group_box)
            boxes: List[QCheckBox] = []
            for ref in members:
                item = QTreeWidgetItem()
                if parent is not None:
                    parent.addChild(item)
                else:
                    self.branch_tree.addTopLevelItem(item)
                box = QCheckBox(ref.short_name)
                box.setChecked(previously is None or ref.full_name in previously)
                box.setToolTip(ref.full_name)
                box.setProperty("ref", ref.full_name)
                if ref.is_current:
                    font = QFont(box.font())
                    font.setBold(True)
                    box.setFont(font)
                box.toggled.connect(self._on_item_changed)
                row = QWidget()
                row_layout = QHBoxLayout(row)
                row_layout.setContentsMargins(4, 0, 2, 0)
                row_layout.setSpacing(4)
                key = branch_key(ref.short_name, ref.kind)
                index = self._branch_colors.get(key)
                if index is not None:
                    swatch = ColorSwatch(self._color_for(index))
                    swatch.colorChosen.connect(lambda color, k=key: self._set_branch_color(k, color))
                    row_layout.addWidget(swatch)
                    self._swatches.append((key, swatch))
                row_layout.addWidget(box, 1)
                self.branch_tree.setItemWidget(item, 0, row)
                boxes.append(box)
            self._branch_boxes.extend(boxes)
            if parent is not None and group_box is not None:
                group_box.clicked.connect(lambda checked, bs=boxes: self._set_boxes(bs, checked))
                self._group_boxes.append((group_box, boxes))
                parent.setExpanded(True)
        self._loading_tree = False
        self._sync_all_check()

    def _set_boxes(self, boxes: List[QCheckBox], checked: bool) -> None:
        self._loading_tree = True
        for box in boxes:
            box.setChecked(checked)
        self._loading_tree = False
        self._sync_all_check()
        self._reload_timer.start()

    @staticmethod
    def _state_of(boxes: List[QCheckBox]) -> Qt.CheckState:
        checked = sum(b.isChecked() for b in boxes)
        return (Qt.CheckState.Unchecked if checked == 0 else
                Qt.CheckState.Checked if checked == len(boxes) else Qt.CheckState.PartiallyChecked)

    def _checked_refs(self) -> List[str]:
        return [b.property("ref") for b in self._branch_boxes if b.isChecked()]

    def _sync_all_check(self) -> None:
        for group_box, boxes in self._group_boxes:
            group_box.setCheckState(self._state_of(boxes))
        self.all_branches_check.setCheckState(self._state_of(self._branch_boxes))

    def _on_all_clicked(self, checked: bool) -> None:
        self._set_boxes(self._branch_boxes, checked)
        self._reload_timer.stop()
        self.reload_commits()

    def _on_item_changed(self, *_args) -> None:
        if self._loading_tree:
            return
        self._sync_all_check()
        self._reload_timer.start()

    # -- couleurs personnalisees -----------------------------------------------
    def _load_custom_colors(self) -> Dict[str, QColor]:
        raw = self._settings.value("custom_branch_colors", "{}", type=str)
        try:
            data = json.loads(raw)
        except ValueError:
            return {}
        return {key: QColor(value) for key, value in data.items() if QColor(value).isValid()}

    def _save_custom_colors(self) -> None:
        data = {key: color.name() for key, color in self._custom_colors.items()}
        self._settings.setValue("custom_branch_colors", json.dumps(data))

    def _rebuild_color_table(self) -> None:
        self._color_table = {index: self._custom_colors[key]
                             for key, index in self._branch_colors.items() if key in self._custom_colors}
        self.graph.set_color_table(self._color_table)

    def _color_for(self, index: int) -> QColor:
        return self._color_table.get(index) or lane_color(index)

    def _set_branch_color(self, key: str, color: QColor) -> None:
        self._custom_colors[key] = color
        self._save_custom_colors()
        self._rebuild_color_table()
        for swatch_key, swatch in self._swatches:
            if swatch_key == key:
                swatch.set_color(color)
        self.graph.viewport().update()
        self._show_details(self.graph.selected_commit())

    # -- theme -------------------------------------------------------------
    def _set_theme(self, mode: str) -> None:
        self._settings.setValue("theme", mode)
        apply_theme(mode)
        self.graph.viewport().update()

    # -- comparaison de 2 branches --------------------------------------------
    def _fill_compare_combos(self, refs: List[RefInfo]) -> None:
        previous = (self.compare_a_combo.currentData(), self.compare_b_combo.currentData())
        current = next((r.full_name for r in refs if r.is_current), None)
        branches = [r for r in refs if r.kind in ("local", "remote")]
        for combo, prev, default in ((self.compare_a_combo, previous[0], current),
                                      (self.compare_b_combo, previous[1], None)):
            combo.blockSignals(True)
            combo.clear()
            for ref in branches:
                combo.addItem(ref.short_name, ref.full_name)
            wanted = prev or default
            index = combo.findData(wanted) if wanted else -1
            combo.setCurrentIndex(index if index >= 0 else min(1, combo.count() - 1))
            combo.blockSignals(False)

    def _on_compare_toggled(self, checked: bool) -> None:
        self.branch_tree.setEnabled(not checked)
        self.all_branches_check.setEnabled(not checked)
        self._reload_timer.stop()
        self.reload_commits()

    # -- commits -------------------------------------------------------------
    def reload_commits(self) -> None:
        if self.repo is None:
            return
        if self.compare_box.isChecked():
            self._reload_compare()
        else:
            self._reload_normal()

    def _reload_normal(self) -> None:
        refs = self._checked_refs()
        keep = self.graph.selected_commit()
        try:
            commits = self.repo.load_commits(refs, COMMIT_LIMIT)
        except GitError as exc:
            QMessageBox.warning(self, "GitUI", str(exc))
            return
        self.graph.empty_message = ("Aucune branche sélectionnée" if not refs else "Aucun commit")
        self.graph.set_commits(commits, self._branch_colors)
        if keep is not None:
            self.graph.select_hash(keep.hash)
        note = f" (limité aux {COMMIT_LIMIT} plus récents)" if len(commits) >= COMMIT_LIMIT else ""
        self.statusbar.showMessage(f"{len(commits)} commits{note} — {len(refs)} branche(s) sélectionnée(s)")

    def _reload_compare(self) -> None:
        ref_a, ref_b = self.compare_a_combo.currentData(), self.compare_b_combo.currentData()
        keep = self.graph.selected_commit()
        if not ref_a or not ref_b or ref_a == ref_b:
            self.graph.empty_message = "Choisissez deux branches différentes à comparer"
            self.graph.set_commits([])
            self.statusbar.showMessage("Comparaison : choisissez deux branches différentes")
            return
        try:
            commits = self.repo.load_commits([ref_a, ref_b], COMMIT_LIMIT)
            hashes_a = self.repo.commit_hashes(ref_a)
            hashes_b = self.repo.commit_hashes(ref_b)
        except GitError as exc:
            QMessageBox.warning(self, "GitUI", str(exc))
            return

        def commit_color(commit_hash: str) -> int:
            in_a, in_b = commit_hash in hashes_a, commit_hash in hashes_b
            if in_a and not in_b:
                return COMPARE_A_COLOR
            if in_b and not in_a:
                return COMPARE_B_COLOR
            return COMPARE_COMMON_COLOR

        self.graph.empty_message = "Aucun commit"
        self.graph.set_commits(commits, self._branch_colors, commit_color)
        if keep is not None:
            self.graph.select_hash(keep.hash)
        only_a = sum(1 for c in commits if c.hash in hashes_a and c.hash not in hashes_b)
        only_b = sum(1 for c in commits if c.hash in hashes_b and c.hash not in hashes_a)
        a_name, b_name = self.compare_a_combo.currentText(), self.compare_b_combo.currentText()
        self.statusbar.showMessage(
            f"Comparaison {a_name} ↔ {b_name} — {only_a} commit(s) propre(s) à {a_name}, "
            f"{only_b} propre(s) à {b_name}")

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
            f'<li><a href="diff:/{quote(path.rsplit(" → ", 1)[-1], safe="/")}">'
            f"<b>{e(s)}</b> {e(path)}</a> <i>({STATUS_LABELS.get(s, s)})</i></li>" for s, path in d.files[:300])
        more = f"<p>… {len(d.files) - 300} fichiers de plus</p>" if len(d.files) > 300 else ""
        self.detail_view.setHtml(
            f"<p>{badges}</p>"
            f"<p><b>Commit</b> <code>{d.hash}</code><br>"
            f"<b>Auteur</b> {e(d.author)} &lt;{e(d.email)}&gt;<br>"
            f"<b>Date</b> {d.date:%Y-%m-%d %H:%M:%S}<br>"
            f"<b>Parents</b> {parents}</p>"
            f"<pre style='font-size:13px'>{e(d.message)}</pre>"
            f"<p><b>{len(d.files)} fichier(s) modifié(s)</b></p><ul>{files}</ul>{more}")

    def _show_diff(self, commit: Commit, path: str) -> None:
        if self.repo is None:
            return
        try:
            parent = commit.parents[0] if commit.parents else None
            diff_text = self.repo.file_diff(commit.hash, path, parent)
        except GitError as exc:
            self.detail_view.setPlainText(str(exc))
            return
        e = html.escape
        lines = diff_text.splitlines() or ["(aucune différence — fichier binaire identique ou renommage pur)"]
        body = "\n".join(_diff_line_html(line) for line in lines[:DIFF_LINE_LIMIT])
        more = (f"<p>… diff tronqué ({len(lines) - DIFF_LINE_LIMIT} ligne(s) de plus)</p>"
                if len(lines) > DIFF_LINE_LIMIT else "")
        self.detail_view.setHtml(
            f'<p><a href="back:">&larr; Retour au commit</a></p>'
            f"<p><b>{e(path)}</b> &mdash; <code>{commit.short_hash}</code></p>"
            f"<pre style='font-size:12px; white-space:pre-wrap'>{body}</pre>{more}")

    def _on_anchor(self, url: QUrl) -> None:
        if url.scheme() == "commit":
            if not self.graph.select_hash(url.path()):
                self.statusbar.showMessage("Ce commit n'est pas dans les branches sélectionnées.", 5000)
        elif url.scheme() == "diff":
            commit = self.graph.selected_commit()
            if commit is not None:
                self._show_diff(commit, unquote(url.path().lstrip("/")))
        elif url.scheme() == "back":
            self._show_details(self.graph.selected_commit())
