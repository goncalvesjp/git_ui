"""Vue graphique des commits : graphe des branches + sujet + auteur + date + hash court."""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QKeyEvent, QMouseEvent, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QAbstractScrollArea

from core.git_repo import Commit, Decoration
from core.branch_colors import decoration_color
from core.graph_layout import GraphRow, compute_graph

ROW_H = 26
LANE_W = 16
NODE_R = 5
MAX_VISIBLE_LANES = 14
AUTHOR_W, DATE_W, HASH_W = 140, 120, 64

LANE_COLORS = ["#4e9af1", "#e5734a", "#57b560", "#c26be0", "#e0b43a", "#2fb8b8", "#e0507a", "#8a8f98"]
BADGE_COLORS = {"local": "#3f8f4a", "remote": "#3a6fb0", "tag": "#b08a1f", "head": "#8a3fb0"}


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
        self._selected = -1
        self.empty_message = ""
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.verticalScrollBar().setSingleStep(ROW_H)

    # -- donnees -------------------------------------------------------------
    def set_commits(self, commits: Sequence[Commit], branch_colors: Optional[Dict[str, int]] = None) -> None:
        self._commits = list(commits)
        self._branch_colors = branch_colors or {}
        self._rows, self._max_lanes = compute_graph(self._commits, self._tip_color)
        self._selected = -1
        self._update_scrollbar()
        self.viewport().update()
        self.commitSelected.emit(None)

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
    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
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

        right = width - 8
        x_hash = right - HASH_W
        x_date = x_hash - DATE_W
        x_author = x_date - AUTHOR_W
        mid = QRectF(0, y, 0, ROW_H)

        x = graph_w + 4
        p.save()
        for deco in commit.decorations:
            x = self._paint_badge(p, deco, x, y, max_x=x_author - 40)
        p.restore()

        subject_w = max(30, x_author - x - 8)
        p.setPen(text_color)
        p.drawText(QRectF(x, y, subject_w, ROW_H), Qt.AlignmentFlag.AlignVCenter,
                   fm.elidedText(commit.subject, Qt.TextElideMode.ElideRight, int(subject_w)))
        if x_author > graph_w + 100:
            p.setPen(muted)
            p.drawText(QRectF(x_author, y, AUTHOR_W - 8, ROW_H), Qt.AlignmentFlag.AlignVCenter,
                       fm.elidedText(commit.author, Qt.TextElideMode.ElideRight, AUTHOR_W - 8))
            p.drawText(QRectF(x_date, y, DATE_W - 8, ROW_H), Qt.AlignmentFlag.AlignVCenter,
                       commit.date.strftime("%Y-%m-%d %H:%M"))
            mono = QFont("Menlo")
            mono.setStyleHint(QFont.StyleHint.Monospace)
            p.setFont(mono)
            p.drawText(QRectF(x_hash, y, HASH_W, ROW_H), Qt.AlignmentFlag.AlignVCenter, commit.short_hash)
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
        p.setBrush(lane_color(branch) if branch is not None else QColor(BADGE_COLORS.get(deco.kind, "#666666")))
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
            pen = QPen(lane_color(color), 2)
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
        p.setPen(QPen(lane_color(row.color), 2))
        p.setBrush(base if row.is_merge else lane_color(row.color))
        p.drawEllipse(QPointF(node, mid), NODE_R, NODE_R)
        p.restore()
