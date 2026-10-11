from core.branch_colors import assign_colors, decoration_color
from core.git_repo import Decoration, RefInfo


def test_remote_shares_local_color_and_branches_differ():
    refs = [RefInfo("refs/heads/develop", "develop", "local"), RefInfo("refs/heads/main", "main", "local"),
            RefInfo("refs/remotes/origin/develop", "origin/develop", "remote")]
    colors = assign_colors(refs)
    assert colors["develop"] != colors["main"]
    assert decoration_color(Decoration("origin/develop", "remote"), colors) == colors["develop"]
    assert decoration_color(Decoration("v1", "tag"), colors) is None
