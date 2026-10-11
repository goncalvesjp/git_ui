from PyQt6.QtCore import Qt

from core.git_explorer import GitExplorer


def test_branch_selection_filters_graph(repo_dir):
    win = GitExplorer(str(repo_dir))
    assert win.all_branches_check.checkState() == Qt.CheckState.Checked
    assert len(win.graph._commits) == 5

    # decocher « other » -> selection partielle, o1 disparait
    other = next(i for i in win._leaf_items() if i.text(0) == "other")
    other.setCheckState(0, Qt.CheckState.Unchecked)
    assert win.all_branches_check.checkState() == Qt.CheckState.PartiallyChecked
    win.reload_commits()
    assert "o1" not in {c.subject for c in win.graph._commits}

    # tout decocher puis « toutes »
    win.all_branches_check.setChecked(False)
    win._on_all_clicked(False)
    assert win.graph._commits == []
    win._on_all_clicked(True)
    assert len(win.graph._commits) == 5


def test_click_commit_shows_message(repo_dir):
    win = GitExplorer(str(repo_dir))
    win.graph.select_hash(next(c.hash for c in win.graph._commits if c.subject == "f1"))
    assert "corps du message" in win.detail_view.toPlainText()
    assert "f.txt" in win.detail_view.toPlainText()


def test_paint_does_not_crash(repo_dir):
    win = GitExplorer(str(repo_dir))
    win.resize(1000, 600)
    assert not win.grab().isNull()
