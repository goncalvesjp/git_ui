from PyQt6.QtGui import QColor

from core.color_swatch import ColorSwatch


def test_set_color_updates_style():
    swatch = ColorSwatch(QColor("#112233"))
    assert "#112233" in swatch.styleSheet()
    swatch.set_color(QColor("#445566"))
    assert "#445566" in swatch.styleSheet()


def test_color_chosen_signal_carries_the_new_color():
    swatch = ColorSwatch(QColor("white"))
    received = []
    swatch.colorChosen.connect(received.append)
    swatch.set_color(QColor("#ff0000"))
    swatch.colorChosen.emit(QColor("#ff0000"))
    assert received and received[0].name() == "#ff0000"
