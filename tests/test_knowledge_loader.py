"""P1 — Knowledge loader over the real Frankenstein / Dracula metagraphs.

Reproduces the paper's §6.7 corpus sizes (Table 2):
    Frankenstein 3,286 · Dracula 6,072 · Combined 9,358 base facts.

The example databases live outside the repo; set ``SOKA_EXAMPLE_DIR`` to their
parent folder (default: the author's local path).  The test skips if absent.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from soka.Knowledge import Knowledge
from soka.types import VertexKind

_DEFAULT = r"C:\Users\sreekans\OneDrive - NTNU\Documents\Claude\Projects\Lingua Primae - Frankenstein"
EXAMPLE_DIR = Path(os.environ.get("SOKA_EXAMPLE_DIR", _DEFAULT))
FRANK = EXAMPLE_DIR / "frankenstein_output" / "graph.s3db"
DRAC = EXAMPLE_DIR / "dracula_output" / "graph.s3db"

pytestmark = pytest.mark.skipif(
    not (FRANK.exists() and DRAC.exists()),
    reason=f"example databases not found under {EXAMPLE_DIR}",
)


@pytest.fixture(scope="module")
def frank():
    with Knowledge(str(FRANK)) as kb:
        yield kb.get_all()


@pytest.fixture(scope="module")
def drac():
    with Knowledge(str(DRAC)) as kb:
        yield kb.get_all()


def test_corpus_sizes(frank, drac):
    assert frank.num_arcs == 3286        # paper Table 2
    assert drac.num_arcs == 6072


def test_combined_merges_by_name_and_accumulates_arcs(frank, drac):
    combined = frank.union(drac)
    assert combined.num_arcs == 9358                       # = 3286 + 6072
    assert combined.num_arcs == frank.num_arcs + drac.num_arcs
    # vertices merge by name (inclusion–exclusion)
    shared = set(frank.vertices) & set(drac.vertices)
    assert combined.num_vertices == (
        frank.num_vertices + drac.num_vertices - len(shared)
    )
    # the paper's example shared vocabulary
    for w in ("man", "eye", "dear", "poor", "night"):
        assert w in shared


def test_encoding_is_canonical(drac):
    kinds = {v.kind for v in drac.vertices.values()}
    assert kinds <= {int(k) for k in VertexKind}          # 10..80
    arc_types = {a.type for v in drac.vertices.values() for a in v.arcs}
    assert arc_types <= {10, 20, 30, 40, 50, 60, 70}


def test_slice_is_bounded():
    with Knowledge(str(DRAC)) as kb:
        sub = kb.slice("man", depth=1)
        full = kb.get_all().num_vertices
    assert sub.root is not None and sub.root.name == "man"
    assert "man" in sub.vertices
    assert 1 <= sub.num_vertices < full
