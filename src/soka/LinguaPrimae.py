#!/usr/bin/env python3
# soka/lingua_prima.py
# Lingua Primae — the seven language atomics that form the minimal
# compositional vocabulary of SOKA.
#
# Each atomic is a typed triple  (subject, predicate_type, object)
# augmented with temporal and epistemic metadata.  Together they
# constitute the primitive unit of representation in the metagraph.

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import IntEnum
from typing import Optional


# ─────────────────────────────────────────────────────────────────────────────
# The seven atomic types (Section 4.2 of the paper)
# ─────────────────────────────────────────────────────────────────────────────

class AtomicType(IntEnum):
    """Seven language primitives sufficient to express all truth-apt
    propositions required for general knowledge representation.

    The integer values map directly to the 'type' column in the arcs
    table of the SOKA graph database.
    """

    ATTRIBUTION    = 0   # Assigning a property to an entity.
                         # "Socrates is wise."
    CLASSIFICATION = 1   # Placing an entity under a category.
                         # "Socrates is a man."
    RELATION       = 2   # A directed association irreducible to attribution.
                         # "Plato was taught by Socrates."
    COLLECTION     = 3   # Membership in an aggregation.
                         # "Socrates is a Greek."
    DENOTATION     = 4   # Identity of two references to the same entity.
                         # "Leonidas is [the] King."
    OPERATION      = 5   # A production rule transforming one entity into another.
                         # "Wood (fire) → ash."
    TRANSITION     = 6   # A conditional causal dependence between events.
                         # "Fire causes smoke."


# Human-readable labels
ATOMIC_LABELS: dict[AtomicType, str] = {
    AtomicType.ATTRIBUTION:    "attribution",
    AtomicType.CLASSIFICATION: "classification",
    AtomicType.RELATION:       "relation",
    AtomicType.COLLECTION:     "collection",
    AtomicType.DENOTATION:     "denotation",
    AtomicType.OPERATION:      "operation",
    AtomicType.TRANSITION:     "transition",
}

# Reverse lookup: label string → AtomicType
ATOMIC_BY_LABEL: dict[str, AtomicType] = {
    v: k for k, v in ATOMIC_LABELS.items()
}


def _now_iso() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


def _new_guid() -> str:
    return str(uuid.uuid1()).lower()


# ─────────────────────────────────────────────────────────────────────────────
# Canonical on-disk arc-type encoding
# ─────────────────────────────────────────────────────────────────────────────
# The metagraph stores an arc's primitive as ``(AtomicType + 1) * 10`` → 10..70,
# matching the extractor's encoding (see PLAN.A.md §6.1 / CHANGELOG).  The Python
# AtomicType (0..6) remains the in-memory API; only the persisted integer differs.

def arc_type(atomic: "AtomicType") -> int:
    """Canonical on-disk arc ``type`` for a lingua-primae primitive (10..70)."""
    return (int(atomic) + 1) * 10


def atomic_of(arc_type_value: int) -> "AtomicType":
    """Inverse of :func:`arc_type`: the AtomicType for an on-disk arc type."""
    return AtomicType(arc_type_value // 10 - 1)


# ─────────────────────────────────────────────────────────────────────────────
# LanguageAtomic — the fundamental unit of knowledge in SOKA
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class LanguageAtomic:
    """A typed knowledge primitive of the form (subject, type, object).

    Attributes
    ----------
    subject     : Name of the subject concept vertex.
    atomic_type : One of the seven AtomicType values.
    object_     : Name of the object concept vertex.
    guid        : Unique identifier for this atomic (links to its arc-node
                  vertex in the metagraph).
    confidence  : Epistemic confidence in [0.0, 1.0].
    valid_from  : ISO-8601 timestamp from which this atomic is asserted.
    valid_until : ISO-8601 timestamp at which this atomic was superseded,
                  or None if currently active.
    version     : Monotonically increasing version number.
    supersedes  : GUID of the atomic this one replaces, or None.
    context     : Optional name of a context concept vertex (used by the
                  deliberative process to scope conflict resolution).
    """

    subject      : str
    atomic_type  : AtomicType
    object_      : str
    guid         : str            = field(default_factory=_new_guid)
    confidence   : float          = 1.0
    valid_from   : str            = field(default_factory=_now_iso)
    valid_until  : Optional[str]  = None
    version      : int            = 1
    supersedes   : Optional[str]  = None
    context      : Optional[str]  = None

    # ── Derived helpers ───────────────────────────────────────────────────────

    @property
    def is_active(self) -> bool:
        """True when this atomic has not been superseded."""
        return self.valid_until is None

    @property
    def label(self) -> str:
        """Human-readable type label."""
        return ATOMIC_LABELS[self.atomic_type]

    def __str__(self) -> str:
        status = "active" if self.is_active else f"superseded {self.valid_until}"
        return (
            f"[{self.label}] {self.subject!r} → {self.object_!r}  "
            f"(conf={self.confidence:.2f}, {status})"
        )

    def __repr__(self) -> str:
        return (
            f"LanguageAtomic(subject={self.subject!r}, "
            f"type={self.label}, object={self.object_!r}, "
            f"guid={self.guid[:8]}...)"
        )
