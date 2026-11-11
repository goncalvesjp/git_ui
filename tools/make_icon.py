# SPDX-License-Identifier: GPL-3.0-or-later
"""Genere assets/icon.png (1024 px) et, sur macOS, assets/icon.icns. Usage : python tools/make_icon.py"""
import os
import shutil
import subprocess
import sys
import tempfile

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QGuiApplication, QImage, QPainter, QPainterPath, QPen

ASSETS = os.path.join(os.path.dirname(__file__), "..", "assets")
BLUE, ORANGE, GREEN = "#4e9af1", "#e5734a", "#57b560"


def draw(size: int) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 1024, size / 1024)

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#1f2430"))
    p.drawRoundedRect(QRectF(48, 48, 928, 928), 210, 210)

    def line(color, pts, width=64):
        path = QPainterPath(QPointF(*pts[0]))
        for ctrl in pts[1:]:
            path.cubicTo(QPointF(*ctrl[0]), QPointF(*ctrl[1]), QPointF(*ctrl[2]))
        p.setPen(QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

    x1, x2 = 350, 674
    fork, mid, merge = 330, 512, 694
    line(BLUE, [(x1, 180), ((x1, 400), (x1, 640), (x1, 844))])              # branche principale
    line(ORANGE, [(x1, fork), ((x1, 440), (x2, 400), (x2, mid))])           # bifurcation
    line(ORANGE, [(x2, mid), ((x2, 624), (x1, 584), (x1, merge))])          # fusion

    def node(color, x, y):
        p.setPen(QPen(QColor("#1f2430"), 26))
        p.setBrush(QBrush(QColor(color)))
        p.drawEllipse(QPointF(x, y), 62, 62)

    node(BLUE, x1, 180)
    node(GREEN, x1, fork)
    node(ORANGE, x2, mid)
    node(GREEN, x1, merge)
    node(BLUE, x1, 844)
    p.end()
    return img


def main() -> None:
    os.makedirs(ASSETS, exist_ok=True)
    _app = QGuiApplication(sys.argv[:1] + ["-platform", "offscreen"])
    draw(1024).save(os.path.join(ASSETS, "icon.png"))
    if sys.platform == "darwin" and shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as tmp:
            iconset = os.path.join(tmp, "icon.iconset")
            os.makedirs(iconset)
            for base in (16, 32, 128, 256, 512):
                draw(base).save(os.path.join(iconset, f"icon_{base}x{base}.png"))
                draw(base * 2).save(os.path.join(iconset, f"icon_{base}x{base}@2x.png"))
            subprocess.run(["iconutil", "-c", "icns", iconset, "-o", os.path.join(ASSETS, "icon.icns")], check=True)


if __name__ == "__main__":
    main()
