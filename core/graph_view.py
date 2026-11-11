# SPDX-License-Identifier: GPL-3.0-or-later
"""Vue graphique des commits : graphe des branches + sujet + auteur + date + hash court."""
from __future__ import annotations

from typing import Callable, Dict, List, Optional, Sequence

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (QColor, QFont, QFontMetrics, QKeyEvent, QMouseEvent, QPainter, QPainterPath, QPen,
                         QStandardItemModel)
from PyQt6.QtWidgets import QAbstractScrollArea, QHeaderView

from core.git_repo import Commit, Decoration
from core.branch_colors import decoration_color
from core.graph_layout import GraphRow, compute_graph

ROW_H = 26
LANE_W = 16
NODE_R = 5
MAX_VISIBLE_LANES = 14
COLUMNS = ["Description", "Auteur", "Date", "Commit", ""]  # derniere : cellule vide qui absorbe le reste
INITIAL_WIDTHS = {1: 150, 2: 130, 3: 80}  # Description suit la largeur de la fenetre
MIN_DESC_W = 200
CELL_PAD = 6

LANE_COLORS = ["#4e9af1", "#e5734a", "#57b560", "#c26be0", "#e0b43a", "#2fb8b8", "#e0507a", "#8a8f98"]
BADGE_COLORS = {"local": "#3f8f4a", "remote": "#3a6fb0", "tag": "#b08a1f", "head": "#8a3fb0"}

# Mode « comparer 2 branches » : A, B, et l'historique commun aux deux. Indices decales hors de la
# plage des branches reelles (qui commence a 0) pour ne jamais recevoir une couleur personnalisee
# destinee a une branche ; le modulo sur LANE_COLORS retombe neanmoins sur les memes teintes qu'avant.
COMPARE_A_COLOR = 10_000
COMPARE_B_COLOR = 10_001
COMPARE_COMMON_COLOR = 10_007


def lane_color(index: int) -> QColor:
    return QColor(LANE_COLORS[index % len(LANE_COLORS)])


class CommitGraphView(QAbstractScrollArea):
    """Liste de commits dessinee a la main (seules les lignes visibles sont peintes)."""

    commitSelected = pyqtSignal(object)  # Commit | None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._commits: List[Commit] = []
        self._rows: List[GraphRow] = []
        self._max_lanes = 1
        self._branch_colors: Dict[str, int] = {}
        self._commit_color: Optional[Callable[[str], int]] = None
        self._color_table: Dict[int, QColor] = {}
        self._selected = -1
        self.empty_message = ""
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.verticalScrollBar().setSingleStep(ROW_H)

        # En-tete redimensionnable : QHeaderView autonome, place au-dessus du viewport.
        # Une colonne vide finale s'etire : les quatre autres se redimensionnent chacune
        # par leur propre separateur, sans pousser Commit hors de l'ecran.
        self._header = QHeaderView(Qt.Orientation.Horizontal, self)
        self._header_model = QStandardItemModel(0, len(COLUMNS), self)
        self._header_model.setHorizontalHeaderLabels(COLUMNS)
        self._header.setModel(self._header_model)
        self._header.setStretchLastSection(True)
        self._header.setMinimumSectionSize(40)
        self._header.setSectionsMovable(False)
        for col, width in INITIAL_WIDTHS.items():
            self._header.resizeSection(col, width)
        self._adjusting = False
        self._header.sectionResized.connect(self._on_section_resized)
        self.setViewportMargins(0, self._header.sizeHint().height(), 0, 0)

    # -- donnees -------------------------------------------------------------
    def set_commits(self, commits: Sequence[Commit], branch_colors: Optional[Dict[str, int]] = None,
                    commit_color: Optional[Callable[[str], int]] = None) -> None:
        """`commit_color` (hash -> couleur) active le mode comparaison : il prime sur les
        couleurs par branche pour le dessin du graphe (noeuds et liens)."""
        self._commits = list(commits)
        self._branch_colors = branch_colors or {}
        self._commit_color = commit_color
        self._rows, self._max_lanes = compute_graph(self._commits, self._tip_color, self._commit_color)
        self._selected = -1
        self._update_scrollbar()
        self.viewport().update()
        self.commitSelected.emit(None)

    def set_color_table(self, color_table: Dict[int, QColor]) -> None:
        """Couleurs personnalisees (indice de branche -> QColor), en complement de `LANE_COLORS`."""
        self._color_table = color_table
        self.viewport().update()

    def _color_for(self, index: int) -> QColor:
        return self._color_table.get(index) or lane_color(index)

    def _tip_color(self, commit: Commit) -> Optional[int]:
        for deco in commit.decorations:
            color = decoration_color(deco, self._branch_colors)
            if color is not None:
                return color
        return None

    def selected_commit(self) -> Optional[Commit]:
        return self._commits[self._selected] if 0 <= self._selected < len(self._commits) else None

    def select_hash(self, commit_hash: str) -> bool:
        for i, c in enumerate(self._commits):
            if c.hash.startswith(commit_hash):
                self._select(i)
                return True
        return False

    def _select(self, index: int) -> None:
        if not self._commits:
            return
        index = max(0, min(index, len(self._commits) - 1))
        changed = index != self._selected
        self._selected = index
        bar = self.verticalScrollBar()
        top, bottom = index * ROW_H, (index + 1) * ROW_H
        if top < bar.value():
            bar.setValue(top)
        elif bottom > bar.value() + self.viewport().height():
            bar.setValue(bottom - self.viewport().height())
        self.viewport().update()
        if changed:
            self.commitSelected.emit(self._commits[index])

    def _update_scrollbar(self) -> None:
        bar = self.verticalScrollBar()
        view_h = self.viewport().height()
        bar.setRange(0, max(0, len(self._commits) * ROW_H - view_h))
        bar.setPageStep(view_h)

    # -- evenements ----------------------------------------------------------
    def _on_section_resized(self, index: int, old: int, new: int) -> None:
        # Elargir Auteur / Date / Commit retrecit Description (jusqu'a son minimum),
        # ce qui garde toutes les colonnes visibles.
        if index in (1, 2, 3) and not self._adjusting:
            self._adjusting = True
            self._header.resizeSection(0, max(MIN_DESC_W, self._header.sectionSize(0) - (new - old)))
            self._adjusting = False
        self.viewport().update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        width = self.viewport().width()
        self._header.setGeometry(self.frameWidth(), self.frameWidth(), width, self._header.sizeHint().height())
        fixed = sum(self._header.sectionSize(i) for i in (1, 2, 3))
        self._adjusting = True
        self._header.resizeSection(0, max(MIN_DESC_W, width - fixed))
        self._adjusting = False
        self._update_scrollbar()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            row = (int(event.position().y()) + self.verticalScrollBar().value()) // ROW_H
            if 0 <= row < len(self._commits):
                self._select(row)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        page = max(1, self.viewport().height() // ROW_H)
        steps = {Qt.Key.Key_Down: 1, Qt.Key.Key_Up: -1, Qt.Key.Key_PageDown: page, Qt.Key.Key_PageUp: -page}
        key = event.key()
        if key in steps:
            self._select((self._selected if self._selected >= 0 else 0) + steps[key])
        elif key == Qt.Key.Key_Home:
            self._select(0)
        elif key == Qt.Key.Key_End:
            self._select(len(self._commits) - 1)
        else:
            super().keyPressEvent(event)

    # -- dessin --------------------------------------------------------------
    def paintEvent(self, event) -> None:
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        painter.fillRect(self.viewport().rect(), pal.base())
        if not self._commits:
            painter.setPen(pal.placeholderText().color())
            painter.drawText(self.viewport().rect(), Qt.AlignmentFlag.AlignCenter, self.empty_message)
            return
        offset = self.verticalScrollBar().value()
        first = offset // ROW_H
        last = min(len(self._commits), (offset + self.viewport().height()) // ROW_H + 1)
        for i in range(first, last):
            self._paint_row(painter, i, i * ROW_H - offset)

    def _paint_row(self, p: QPainter, index: int, y: int) -> None:
        pal = self.palette()
        width = self.viewport().width()
        selected = index == self._selected
        if selected:
            p.fillRect(0, y, width, ROW_H, pal.highlight())
        elif index % 2:
            p.fillRect(0, y, width, ROW_H, pal.alternateBase())

        graph_w = min(self._max_lanes, MAX_VISIBLE_LANES) * LANE_W + 12
        self._paint_graph(p, self._rows[index], y, graph_w, selected)

        commit = self._commits[index]
        text_color = pal.highlightedText().color() if selected else pal.text().color()
        muted = text_color if selected else pal.placeholderText().color()
        fm = p.fontMetrics()

        h = self._header
        x_author, x_date, x_hash = (h.sectionPosition(i) + CELL_PAD for i in (1, 2, 3))
        w_author, w_date, w_hash = (h.sectionSize(i) - 2 * CELL_PAD for i in (1, 2, 3))

        x = graph_w + 4
        p.save()
        for deco in commit.decorations:
            x = self._paint_badge(p, deco, x, y, max_x=x_author - 40)
        p.restore()

        subject_w = max(30, x_author - CELL_PAD - x)
        p.setPen(text_color)
        p.drawText(QRectF(x, y, subject_w, ROW_H), Qt.AlignmentFlag.AlignVCenter,
                   fm.elidedText(commit.subject, Qt.TextElideMode.ElideRight, int(subject_w)))
        p.setPen(muted)
        p.drawText(QRectF(x_author, y, w_author, ROW_H), Qt.AlignmentFlag.AlignVCenter,
                   fm.elidedText(commit.author, Qt.TextElideMode.ElideRight, max(0, w_author)))
        p.drawText(QRectF(x_date, y, w_date, ROW_H), Qt.AlignmentFlag.AlignVCenter,
                   fm.elidedText(commit.date.strftime("%Y-%m-%d %H:%M"), Qt.TextElideMode.ElideRight, max(0, w_date)))
        mono = QFont("Menlo")
        mono.setStyleHint(QFont.StyleHint.Monospace)
        p.setFont(mono)
        p.drawText(QRectF(x_hash, y, w_hash, ROW_H), Qt.AlignmentFlag.AlignVCenter, commit.short_hash)
        p.setFont(self.font())

    def _paint_badge(self, p: QPainter, deco: Decoration, x: float, y: int, max_x: float) -> float:
        font = QFont(self.font())
        font.setPointSizeF(max(7.0, font.pointSizeF() - 1))
        font.setBold(deco.is_current)
        fm = QFontMetrics(font)
        label = ("● " if deco.is_current and deco.kind == "local" else "") + deco.name
        w = fm.horizontalAdvance(label) + 12
        if x + w > max_x:
            return x
        rect = QRectF(x, y + 4, w, ROW_H - 8)
        p.setPen(Qt.PenStyle.NoPen)
        branch = decoration_color(deco, self._branch_colors)
        p.setBrush(self._color_for(branch) if branch is not None else QColor(BADGE_COLORS.get(deco.kind, "#666666")))
        p.drawRoundedRect(rect, 4, 4)
        p.setFont(font)
        p.setPen(QColor("white"))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)
        p.setFont(self.font())
        return x + w + 4

    def _paint_graph(self, p: QPainter, row: GraphRow, y: int, graph_w: int, selected: bool) -> None:
        def cx(lane: int) -> float:
            return 8 + lane * LANE_W + LANE_W / 2

        top, mid, bottom = float(y), y + ROW_H / 2, float(y + ROW_H)
        node = cx(row.lane)
        p.save()
        p.setClipRect(0, y, graph_w, ROW_H)
        p.setBrush(Qt.BrushStyle.NoBrush)

        def link(x1: float, y1: float, x2: float, y2: float, color: int) -> None:
            pen = QPen(self._color_for(color), 2)
            p.setPen(pen)
            if x1 == x2:
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
            else:
                path = QPainterPath(QPointF(x1, y1))
                ym = (y1 + y2) / 2
                path.cubicTo(QPointF(x1, ym), QPointF(x2, ym), QPointF(x2, y2))
                p.drawPath(path)

        for lane, color in row.through:
            link(cx(lane), top, cx(lane), bottom, color)
        for lane, color in row.top:
            link(cx(lane), top, node, mid, color)
        for lane, color in row.bottom:
            link(node, mid, cx(lane), bottom, color)

        base = self.palette().base().color()
        p.setPen(QPen(self._color_for(row.color), 2))
        p.setBrush(base if row.is_merge else self._color_for(row.color))
        p.drawEllipse(QPointF(node, mid), NODE_R, NODE_R)
        p.restore()
