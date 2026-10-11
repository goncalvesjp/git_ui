from datetime import datetime

from core.git_repo import Commit
from core.graph_layout import compute_graph


def c(h, *parents):
    return Commit(h, tuple(parents), "a", datetime.now(), h)


def test_linear_history_uses_single_lane():
    rows, width = compute_graph([c("c", "b"), c("b", "a"), c("a")])
    assert width == 1
    assert [r.lane for r in rows] == [0, 0, 0]
    assert rows[0].bottom == [(0, rows[0].color)]
    assert rows[2].bottom == []


def test_merge_opens_second_lane_and_closes_it():
    # m (parents b, f) ; f -> a ; b -> a
    rows, width = compute_graph([c("m", "b", "f"), c("f", "a"), c("b", "a"), c("a")])
    assert width == 2
    assert rows[0].is_merge and [s[0] for s in rows[0].bottom] == [0, 1]
    assert rows[1].lane == 1 and [s[0] for s in rows[1].through] == [0]
    # b rejoint la voie de `a` (deja attendu en voie 1) et libere la voie 0
    assert rows[2].lane == 0 and [s[0] for s in rows[2].bottom] == [1]
    assert rows[3].lane == 1 and [s[0] for s in rows[3].top] == [1]


def test_independent_tips_get_distinct_lanes_and_colors():
    rows, width = compute_graph([c("x", "r"), c("y", "r"), c("r")])
    assert [r.lane for r in rows[:2]] == [0, 1]
    assert rows[0].color != rows[1].color
    assert width == 2


def test_empty():
    assert compute_graph([]) == ([], 1)


def test_tip_color_is_used_for_new_lane_and_propagated():
    rows, _ = compute_graph([c("b", "a"), c("a")], tip_color=lambda commit: 5 if commit.hash == "b" else None)
    assert rows[0].color == 5 and rows[1].color == 5
