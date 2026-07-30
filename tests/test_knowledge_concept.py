"""P0 — Concept: stable name-hash id, clone, adjacency."""

from __future__ import annotations

from soka.Concept import Arc, Concept


def test_to_id_is_stable_and_name_derived():
    assert Concept.to_id("Pluto") == Concept.to_id("Pluto")
    assert Concept.to_id("Pluto") != Concept.to_id("Planet")
    # id defaults to the name hash
    assert Concept("Pluto").id == Concept.to_id("Pluto")
    assert isinstance(Concept("Pluto").id, int)


def test_explicit_id_and_kind_preserved():
    c = Concept("Sun", id=42, weight=2.0, kind=10)
    assert (c.id, c.weight, c.kind, c.name) == (42, 2.0, 10, "Sun")


def test_clone_copies_scalars_not_arcs():
    a = Concept("A")
    b = Concept("B")
    a.arcs.append(Arc(a, b))
    clone = Concept.clone(a)
    assert (clone.name, clone.id, clone.kind) == (a.name, a.id, a.kind)
    assert clone.arcs == []          # clone does not carry adjacency


def test_connected_and_detach():
    a, b = Concept("A"), Concept("B")
    a.arcs.append(Arc(a, b))
    assert a.connected(b) is True
    assert a.detach(b) is True
    assert a.connected(b) is False
    assert a.detach(b) is False
