#!/usr/bin/env python3
# soka/knowledge/types.py
# The single source of truth for the knowledge layer's on-disk encoding.
#
# Canonical encoding (see PLAN.A.md §6.1), both axes as multiples of ten:
#   * arc  ``type`` = (AtomicType + 1) * 10  → 10..70   (derived from AtomicType)
#   * vertex ``kind``                         → 10..80   (VertexKind)
#
# The literary extractor wrote arcs as 10..70 already but vertices as 0..7;
# ``normalize_vertex_kind`` maps that 0..7 into the canonical 10..80 at read time.

from __future__ import annotations

from enum import IntEnum

# arc_type / atomic_of live with AtomicType in LinguaPrimae (single source);
# re-exported here so the knowledge layer has one place for the encoding.
from soka.LinguaPrimae import AtomicType, arc_type, atomic_of


# ── Arc primitives (10..70), derived from AtomicType ──────────────────────────

# Convenience: {AtomicType: 10..70} and human labels
ARC_TYPE: dict[AtomicType, int] = {a: arc_type(a) for a in AtomicType}

ATTRIBUTION    = arc_type(AtomicType.ATTRIBUTION)     # 10
CLASSIFICATION = arc_type(AtomicType.CLASSIFICATION)  # 20
RELATION       = arc_type(AtomicType.RELATION)        # 30
COLLECTION     = arc_type(AtomicType.COLLECTION)      # 40
DENOTATION     = arc_type(AtomicType.DENOTATION)      # 50
OPERATION      = arc_type(AtomicType.OPERATION)       # 60
TRANSITION     = arc_type(AtomicType.TRANSITION)      # 70


# ── Vertex kinds (10..80) ─────────────────────────────────────────────────────

class VertexKind(IntEnum):
    """The eight concept kinds, encoded as multiples of ten (consistent with the
    arc-type encoding).  Maps 1:1 to the extractor's 0..7 vertex types."""
    ENTITY     = 10   # an individual thing            (extractor 0)
    PROPERTY   = 20   # an attribute / quality value   (extractor 1)
    CLASS      = 30   # a kind / category / type       (extractor 2)
    COLLECTION = 40   # an aggregate / group / set     (extractor 3)
    STATE      = 50   # a state / condition            (extractor 4)
    EVENT      = 60   # an event / process             (extractor 5)
    HEURISTIC  = 70   # an operator / production agent (extractor 6)
    RELATION   = 80   # a reified relation / qualifier (extractor 7)


def normalize_vertex_kind(raw) -> int:
    """Map a stored vertex type to the canonical 10..80 encoding.

    * ``None``           → ENTITY (10)      (missing kind)
    * ``0..7``           → ``(raw + 1) * 10`` (extractor encoding)
    * already ``10..80`` → unchanged
    """
    if raw is None:
        return int(VertexKind.ENTITY)
    raw = int(raw)
    if 0 <= raw <= 7:
        return (raw + 1) * 10
    return raw
