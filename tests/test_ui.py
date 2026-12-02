from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication

from core.git_explorer import GitExplorer
from core.graph_view import COMPARE_A_COLOR, COMPARE_B_COLOR, COMPARE_COMMON_COLOR


def test_branch_selection_filters_graph(repo_dir):
    win = GitExplorer(str(repo_dir))
    assert win.all_branches_check.checkState() == Qt.CheckState.Checked
    assert len(win.graph._commits) == 5

    # decocher « other » -> selection partielle, o1 disparait
    other = next(b for b in win._branch_boxes if b.text() == "other")
    other.setChecked(False)
    assert win.all_branches_check.checkState() == Qt.CheckState.PartiallyChecked
    win.reload_commits()
    assert "o1" not in {c.subject for c in win.graph._commits}

    # tout decocher puis « toutes »
    win._on_all_clicked(False)
    assert win.graph._commits == []
    win._on_all_clicked(True)
    assert len(win.graph._commits) == 5


def test_compare_two_branches_colors_graph(repo_dir):
    win = GitExplorer(str(repo_dir))
    win.compare_a_combo.setCurrentIndex(win.compare_a_combo.findText("main"))
    win.compare_b_combo.setCurrentIndex(win.compare_b_combo.findText("other"))
    win.compare_box.setChecked(True)
    assert not win.branch_tree.isEnabled() and not win.all_branches_check.isEnabled()

    def color_of(subject: str):
        index = next(i for i, c in enumerate(win.graph._commits) if c.subject == subject)
        return win.graph._rows[index].color

    # "other" diverge de "main" apres c2 : f1 et le merge sont propres a main, o1 a other.
    assert color_of("f1") == COMPARE_A_COLOR
    assert color_of("merge feature") == COMPARE_A_COLOR
    assert color_of("o1") == COMPARE_B_COLOR
    assert color_of("c1") == COMPARE_COMMON_COLOR
    assert color_of("c2") == COMPARE_COMMON_COLOR

    win.compare_box.setChecked(False)
    assert win.branch_tree.isEnabled()


def test_compare_needs_two_distinct_branches(repo_dir):
    win = GitExplorer(str(repo_dir))
    win.compare_a_combo.setCurrentIndex(win.compare_a_combo.findText("main"))
    win.compare_b_combo.setCurrentIndex(win.compare_b_combo.findText("main"))
    win.compare_box.setChecked(True)
    assert win.graph._commits == []


def test_custom_branch_color_overrides_palette_and_persists(repo_dir):
    win = GitExplorer(str(repo_dir))
    index = win._branch_colors["main"]
    custom = QColor("#ff00aa")
    win._set_branch_color("main", custom)
    assert win._color_table[index] == custom
    assert win.graph._color_for(index) == custom

    # persistance : une nouvelle fenetre relit la couleur personnalisee depuis QSettings
    win2 = GitExplorer(str(repo_dir))
    assert win2._custom_colors["main"] == custom
    assert win2._color_table[win2._branch_colors["main"]] == custom


def test_theme_switch_changes_application_palette_and_persists(repo_dir):
    win = GitExplorer(str(repo_dir))
    win._set_theme("dark")
    dark_base = QApplication.instance().palette().color(QPalette.ColorRole.Base)
    assert dark_base.lightness() < 100

    win._set_theme("light")
    light_base = QApplication.instance().palette().color(QPalette.ColorRole.Base)
    assert light_base.lightness() > 150

    win._set_theme("dark")
    win2 = GitExplorer(str(repo_dir))
    assert win2.action_theme_dark.isChecked()


def test_click_commit_shows_message(repo_dir):
    win = GitExplorer(str(repo_dir))
    win.graph.select_hash(next(c.hash for c in win.graph._commits if c.subject == "f1"))
    assert "corps du message" in win.detail_view.toPlainText()
    assert "f.txt" in win.detail_view.toPlainText()


def test_clicking_a_file_shows_its_diff_and_back_returns_to_commit(repo_dir):
    win = GitExplorer(str(repo_dir))
    win.graph.select_hash(next(c.hash for c in win.graph._commits if c.subject == "f1"))

    win._on_anchor(QUrl("diff:/f.txt"))
    diff_text = win.detail_view.toPlainText()
    assert "Retour au commit" in diff_text
    assert "f.txt" in diff_text and "+f" in diff_text

    win._on_anchor(QUrl("back:"))
    assert "corps du message" in win.detail_view.toPlainText()


def test_paint_does_not_crash(repo_dir):
    win = GitExplorer(str(repo_dir))
    win.resize(1000, 600)
    assert not win.grab().isNull()


def test_columns_are_resizable(repo_dir):
    win = GitExplorer(str(repo_dir))
    win.resize(1200, 600)
    win.show()
    header = win.graph._header
    before = header.sectionSize(1)
    header.resizeSection(1, before + 60)
    assert header.sectionSize(1) == before + 60
    assert header.sectionPosition(2) == header.sectionPosition(1) + before + 60
    assert not win.grab().isNull()


def test_commit_column_resizes_independently(repo_dir):
    win = GitExplorer(str(repo_dir))
    win.resize(1200, 600)
    win.show()
    header = win.graph._header
    date_w, hash_w = header.sectionSize(2), header.sectionSize(3)
    header.resizeSection(3, hash_w + 30)
    assert header.sectionSize(3) == hash_w + 30 and header.sectionSize(2) == date_w


def test_icon_asset_exists_and_loads():
    from PyQt6.QtGui import QIcon

    from core.resources import resource_path

    assert not QIcon(resource_path("assets/icon.png")).isNull()


def test_about_action_shows_dialog(repo_dir):
    from unittest.mock import patch
    win = GitExplorer(str(repo_dir))
    with patch("core.git_explorer.show_about") as show:
        win.action_about.trigger()
    show.assert_called_once_with(win)


def test_about_text_contains_version_and_license():
    from core import about
    text = about.about_text()
    assert about.get_version() != "inconnue" and about.get_version() in text
    assert "GPL" in text


def test_missing_last_repo_is_forgotten_silently(tmp_path, monkeypatch):
    from PyQt6.QtCore import QSettings
    from PyQt6.QtWidgets import QMessageBox
    import core.git_explorer as ge
    s = ge.QSettings("GitUI", "GitUI")
    s.setValue("last_repo", str(tmp_path / "supprime"))
    s.sync()
    monkeypatch.chdir(tmp_path)  # "." n'est pas un depot
    boites = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: boites.append(a))
    win = ge.GitExplorer()
    assert win.repo is None and not boites
    assert not ge.QSettings("GitUI", "GitUI").contains("last_repo")
    win.close()
