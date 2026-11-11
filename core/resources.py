# SPDX-License-Identifier: GPL-3.0-or-later
"""Chemin des ressources, y compris dans un executable PyInstaller (dossier temporaire _MEIPASS)."""
import os
import sys


def resource_path(relative: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, relative)
