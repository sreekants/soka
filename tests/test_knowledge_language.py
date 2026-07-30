"""P4 — Language writes propositions that round-trip back as a Conception,
in the same canonical encoding the literary graphs use."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from soka.Knowledge import Knowledge
from soka.Calculus import Calculus
from soka.types import (
    ATTRIBUTION, CLASSIFICATION, RELATION, DENOTATION, TRANSITION, VertexKind,
)

REPO = Path(__file__).resolve().parents[1]
TEMPLATE = REPO / "data" / "graph.s3db"


@pytest.fixture
def kb(tmp_path):
    db = tmp_path / "spoken.s3db"
    shutil.copy(TEMPLATE, db)
    k = Knowledge(str(db), graph_name="spoken")
    yield k
    k.close()


def test_language_roundtrips_into_a_conception(kb):
    say = kb.speak()
    say.IS_A("Socrates", "man")
    say.HAS("Socrates", "wise")
    say.RELATES("Plato", "Socrates", by="taught")
    say.IS("Leonidas", "King")
    say.CAUSES("fire", "smoke")

    c = kb.get_all()

    # arcs came back with the canonical primitive types
    assert c.get_arc("Socrates", "man").type == CLASSIFICATION       # 20
    assert c.get_arc("Socrates", "wise").type == ATTRIBUTION         # 10
    assert c.get_arc("Leonidas", "King").type == DENOTATION          # 50
    assert c.get_arc("fire", "smoke").type == TRANSITION             # 70

    # the relation kept its qualifier concept as the anchor φ(e)
    rel = c.get_arc("Plato", "Socrates")
    assert rel.type == RELATION and rel.anchor is not None and rel.anchor.name == "taught"

    # endpoints carry their semantic kinds
    assert c.get_vertex("man").kind == int(VertexKind.CLASS)
    assert c.get_vertex("wise").kind == int(VertexKind.PROPERTY)


def test_language_authored_graph_feeds_the_calculus(kb):
    say = kb.speak()
    # two men who share attributes → Shared-Property Similarity should relate them
    for who in ("Socrates", "Plato"):
        say.IS_A(who, "man")
        say.HAS(who, "wise")
        say.HAS(who, "greek")

    firings = Calculus(kb.get_all()).fit(theta=2)
    # they share two properties (wise, greek) → Shared-Property Similarity fires
    sim = [f for f in firings if f.rule.startswith("R12")]
    match = next((f for f in sim if {f.a, f.b} == {"Socrates", "Plato"}), None)
    assert match is not None and match.support == 2
