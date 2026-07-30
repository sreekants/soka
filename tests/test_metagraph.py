"""P3 — the Option-C Metagraph: arc-per-version, arc-keyed temporal metadata,
anchor = qualifier concept, inferred arc-node role, canonical ×10 encoding."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from soka.LinguaPrimae import AtomicType, LanguageAtomic, arc_type
from soka.Metagraph import Metagraph

REPO = Path(__file__).resolve().parents[1]
TEMPLATE = REPO / "data" / "graph.s3db"


@pytest.fixture
def mg(tmp_path):
    db = tmp_path / "t.s3db"
    shutil.copy(TEMPLATE, db)
    with Metagraph(str(db), "test_graph") as m:
        yield m


def test_add_atomic_uses_canonical_encoding_and_arc_props(mg):
    a = LanguageAtomic("Pluto", AtomicType.CLASSIFICATION, "Planet", confidence=0.9)
    arc_id = mg.add_atomic(a)
    c = mg.conn.cursor()

    atype, guid = c.execute(
        "SELECT type, guid FROM arcs WHERE id=?", (arc_id,)).fetchone()
    assert atype == arc_type(AtomicType.CLASSIFICATION) == 20   # ×10 encoding
    assert guid == a.guid                                       # arc guid == atomic guid

    # temporal / epistemic metadata lives on the ARC (arc_* tables), not vertices
    vf = c.execute("SELECT value FROM arc_props WHERE arc_id=? AND name='soka.valid_from'",
                   (arc_id,)).fetchone()
    assert vf is not None
    conf = c.execute("SELECT value FROM arc_float_props WHERE arc_id=? AND name='soka.confidence'",
                     (arc_id,)).fetchone()
    assert abs(conf[0] - 0.9) < 1e-9


def test_concept_vertices_carry_kinds_and_classification_has_no_anchor(mg):
    arc_id = mg.add_atomic(LanguageAtomic("Pluto", AtomicType.CLASSIFICATION, "Planet"))
    c = mg.conn.cursor()
    kinds = [r[0] for r in c.execute(
        "SELECT type FROM vertices WHERE name IN ('Pluto','Planet')")]
    assert kinds and all(k >= 10 for k in kinds)               # VertexKind, not reserved 0/1
    # no reified arc-node vertex, and an unqualified classification has NULL anchor
    assert c.execute("SELECT count(*) FROM vertices WHERE name LIKE 'arc:%'").fetchone()[0] == 0
    assert c.execute("SELECT anchor FROM arcs WHERE id=?", (arc_id,)).fetchone()[0] is None


def test_one_arc_per_version(mg):
    a1 = LanguageAtomic("Pluto", AtomicType.CLASSIFICATION, "DwarfPlanet", confidence=0.7)
    mg.add_atomic(a1)
    a2 = LanguageAtomic("Pluto", AtomicType.CLASSIFICATION, "DwarfPlanet",
                        confidence=1.0, version=2)
    mg.supersede(a1.guid, a2)

    n = mg.conn.execute(
        "SELECT count(*) FROM arcs a "
        "JOIN vertices s ON s.id=a.start JOIN vertices o ON o.id=a.end "
        "WHERE s.name='Pluto' AND o.name='DwarfPlanet' AND a.type=20").fetchone()[0]
    assert n == 2                                              # a distinct arc per version

    active = mg.get_active_atomics("Pluto", AtomicType.CLASSIFICATION)
    assert len(active) == 1
    assert active[0].confidence == 1.0 and active[0].version == 2


def test_anchor_is_qualifier_and_arc_node_role_is_inferred(mg):
    arc_id = mg.add_atomic(
        LanguageAtomic("Plato", AtomicType.RELATION, "Socrates"), qualifier="taught")
    c = mg.conn.cursor()
    anchor = c.execute("SELECT anchor FROM arcs WHERE id=?", (arc_id,)).fetchone()[0]
    qid, = c.execute("SELECT id FROM vertices WHERE name='taught'").fetchone()
    assert anchor == qid                                       # anchor = the qualifier concept
    # "is this concept an arc-node?" is answered by a query, not a reserved kind
    inferred = c.execute("SELECT EXISTS(SELECT 1 FROM arcs WHERE anchor=?)", (qid,)).fetchone()[0]
    assert inferred == 1


def test_supersede_retires_via_arc_props(mg):
    a1 = LanguageAtomic("Pluto", AtomicType.CLASSIFICATION, "Planet")
    id1 = mg.add_atomic(a1)
    mg.supersede(a1.guid, LanguageAtomic(
        "Pluto", AtomicType.CLASSIFICATION, "DwarfPlanet", version=2))

    vu = mg.conn.execute(
        "SELECT value FROM arc_props WHERE arc_id=? AND name='soka.valid_until'",
        (id1,)).fetchone()
    assert vu is not None                                      # retired on the arc itself
    assert {h.object_ for h in mg.get_concept_history("Pluto")} == {"Planet", "DwarfPlanet"}
