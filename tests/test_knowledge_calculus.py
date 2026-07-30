"""P2 — the Concept Calculus, validated against the paper's §6.7 firings.

Corpus tests reproduce the exact meta-concepts the paper reports; a raw-SQL
oracle cross-checks Rule 17; a small synthetic graph exercises bind()-closure.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

from soka.Concept import Concept
from soka.Conception import Conception
from soka.Calculus import Calculus
from soka.Knowledge import Knowledge
from soka.types import CLASSIFICATION

_DEFAULT = r"C:\Users\sreekans\OneDrive - NTNU\Documents\Claude\Projects\Lingua Primae - Frankenstein"
EXAMPLE_DIR = Path(os.environ.get("SOKA_EXAMPLE_DIR", _DEFAULT))
FRANK = EXAMPLE_DIR / "frankenstein_output" / "graph.s3db"
DRAC = EXAMPLE_DIR / "dracula_output" / "graph.s3db"

corpus = pytest.mark.skipif(
    not (FRANK.exists() and DRAC.exists()),
    reason=f"example databases not found under {EXAMPLE_DIR}",
)


def _pair(firings, a, b):
    """Return the firing whose endpoints are {a, b} (order-insensitive), or None."""
    for f in firings:
        if {f.a, f.b} == {a, b}:
            return f
    return None


@pytest.fixture(scope="module")
def drac_firings():
    return Calculus(Knowledge(str(DRAC)).get_all()).fit(theta=3)


# ── Family V — Reification (Rule 17), with a raw-SQL oracle ───────────────────
@corpus
def test_r17_relation_schema_matches_paper_and_oracle(drac_firings):
    r17 = {f.a: f.support for f in drac_firings if f.rule.startswith("R17")}
    assert r17["come"] == 162
    assert r17["go"] == 103
    assert r17["say"] == 98
    assert r17["see"] == 81
    assert r17["take"] == 71

    # raw-SQL oracle over the untouched database (vertex type 7 = RELATION)
    conn = sqlite3.connect(str(DRAC))
    oracle = dict(conn.execute(
        "SELECT vc.name, COUNT(*) FROM arcs r "
        "JOIN vertices vc ON vc.id = r.anchor AND vc.type = 7 "
        "WHERE r.type = 30 GROUP BY r.anchor"
    ).fetchall())
    conn.close()
    for verb in ("come", "go", "say", "see", "take"):
        assert r17[verb] == oracle[verb]


# ── Family IV — Association (Rules 11, 12) ────────────────────────────────────
@corpus
def test_r11_property_association(drac_firings):
    f = _pair([x for x in drac_firings if x.rule.startswith("R11")], "dear", "poor")
    assert f is not None and f.support == 18


@corpus
def test_r12_shared_property_similarity(drac_firings):
    f = _pair([x for x in drac_firings if x.rule.startswith("R12")], "Count", "Lucy")
    assert f is not None and f.support == 6
    assert "eye" in f.witnesses


# ── Family VI — Identity from Similarity (Rule 21) ────────────────────────────
@corpus
def test_r21_identity_recovers_victor_is_frankenstein():
    firings = Calculus(Knowledge(str(FRANK)).get_all()).fit(theta=3)
    f = _pair([x for x in firings if x.rule.startswith("R21")], "Victor", "Frankenstein")
    assert f is not None
    assert f.support == 28              # 7 (Victor·dear) × 4 (Frankenstein·dear)
    assert f.witnesses == ["dear"]


@corpus
def test_fit_exercises_many_rule_families(drac_firings):
    rules = {f.rule.split()[0] for f in drac_firings}
    # deductive, inductive and abductive families all fire
    assert {"R3", "R4", "R7", "R11", "R12", "R17"} <= rules
    assert len(drac_firings) > 1000


# ── bind() closure (no DB) ────────────────────────────────────────────────────
def _isa_chain() -> Conception:
    c = Conception()
    for n in ("a", "b", "c", "d"):
        c.add(Concept(n))
    c.join("a", "b", type=CLASSIFICATION)
    c.join("b", "c", type=CLASSIFICATION)
    c.join("c", "d", type=CLASSIFICATION)
    return c


def test_bind_reaches_transitive_closure():
    # one pass deduces a→c and b→d, but not the two-hop a→d …
    fit = Calculus(_isa_chain()).fit(theta=3)
    isa_fit = {(f.a, f.b) for f in fit if f.rule.startswith("R3")}
    assert ("a", "c") in isa_fit and ("b", "d") in isa_fit
    assert ("a", "d") not in isa_fit

    # … bind re-fires over the abduced facts and closes it.
    bound = Calculus(_isa_chain()).bind(theta=3, max_passes=4)
    isa_bound = {(f.a, f.b) for f in bound if f.rule.startswith("R3")}
    assert ("a", "d") in isa_bound
