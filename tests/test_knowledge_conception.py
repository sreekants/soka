"""P0 — Conception: set algebra over concepts (the prototype's fixtures)."""

from __future__ import annotations

import pytest

from soka.Conception import Conception


@pytest.fixture
def lhs() -> Conception:
    return Conception().load({"A": ["B", "C"], "B": ["D", "C"], "C": ["D"], "D": []})


@pytest.fixture
def rhs() -> Conception:
    return Conception().load({"A": ["B"], "B": ["E", "F"], "E": ["F"], "F": ["B", "E"]})


def names(c: Conception) -> set:
    return set(c.vertices.keys())


def test_load_builds_vertices_and_arcs(lhs):
    assert names(lhs) == {"A", "B", "C", "D"}
    assert lhs.root.name == "A"
    assert lhs.num_arcs == 5           # A→B A→C B→D B→C C→D


def test_union(lhs, rhs):
    u = lhs + rhs
    assert names(u) == {"A", "B", "C", "D", "E", "F"}
    assert names(lhs) == {"A", "B", "C", "D"}      # operands untouched
    assert names(rhs) == {"A", "B", "E", "F"}


def test_intersection(lhs, rhs):
    assert names(lhs / rhs) == {"A", "B"}


def test_difference(lhs, rhs):
    assert names(lhs - rhs) == {"C", "D"}


def test_symmetric_difference(lhs, rhs):
    assert names(lhs % rhs) == {"C", "D", "E", "F"}


def test_clone_is_independent(lhs):
    c = lhs.clone()
    assert names(c) == names(lhs)
    assert c.num_arcs == lhs.num_arcs
    c.remove(c.get_vertex("A"))
    assert "A" not in names(c)
    assert "A" in names(lhs)           # original unaffected


def test_remove_detaches_all_arcs(lhs):
    lhs.remove(lhs.get_vertex("D"))
    assert "D" not in names(lhs)
    # no surviving arc may reference D
    for v in lhs.vertices.values():
        for a in v.arcs:
            assert a.end.name != "D" and a.start.name != "D"
