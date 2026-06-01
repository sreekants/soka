#!/usr/bin/env python3
# soka/conflict.py
# Conflict detection and representation for the SOKA deliberative process.
#
# A *conflict* in SOKA is a pair of simultaneously active atomics that are
# semantically inconsistent: same subject and predicate type, different object.
# This corresponds to the situation the deliberative process Δ must resolve.

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Optional

from soka.LinguaPrimae import AtomicType, LanguageAtomic, _now_iso


# ─────────────────────────────────────────────────────────────────────────────
# Resolution strategies
# ─────────────────────────────────────────────────────────────────────────────

class ResolutionStrategy(IntEnum):
    """How the deliberative process chose to resolve a conflict."""
    CONFIDENCE_WIN  = 0  # Prefer the atomic with higher confidence score.
    RECENCY_WIN     = 1  # Prefer the most recently asserted atomic.
    CONTEXT_SCOPE   = 2  # Both are valid; scoped to different contexts.
    ABSTRACTION     = 3  # Both superseded; a new, more general atomic created.
    MANUAL          = 4  # A human operator made the final call.
    UNRESOLVED      = 5  # No resolution found; conflict flagged for review.


STRATEGY_LABELS = {
    ResolutionStrategy.CONFIDENCE_WIN: "confidence_win",
    ResolutionStrategy.RECENCY_WIN:    "recency_win",
    ResolutionStrategy.CONTEXT_SCOPE:  "context_scope",
    ResolutionStrategy.ABSTRACTION:    "abstraction",
    ResolutionStrategy.MANUAL:         "manual",
    ResolutionStrategy.UNRESOLVED:     "unresolved",
}


# ─────────────────────────────────────────────────────────────────────────────
# Conflict dataclass
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Conflict:
    """A detected semantic contradiction between two active atomics.

    Attributes
    ----------
    alpha       : The first conflicting atomic.
    beta        : The second conflicting atomic.
    detected_at : ISO-8601 timestamp when the conflict was identified.
    guid        : Unique identifier for this conflict record.
    strategy    : Resolution strategy selected by the deliberative process,
                  or UNRESOLVED if not yet addressed.
    resolved_at : ISO-8601 timestamp of resolution, or None if pending.
    winner_guid : GUID of the atomic that was retained (or the new abstraction),
                  or None if unresolved.
    notes       : Free-text explanation of the resolution decision.
    """

    alpha        : LanguageAtomic
    beta         : LanguageAtomic
    detected_at  : str                    = field(default_factory=_now_iso)
    guid         : str                    = field(default_factory=lambda: str(uuid.uuid4()))
    strategy     : ResolutionStrategy     = ResolutionStrategy.UNRESOLVED
    resolved_at  : Optional[str]          = None
    winner_guid  : Optional[str]          = None
    notes        : Optional[str]          = None

    # ── Derived ───────────────────────────────────────────────────────────────

    @property
    def is_resolved(self) -> bool:
        return self.strategy != ResolutionStrategy.UNRESOLVED

    @property
    def subject(self) -> str:
        """The shared subject of the two conflicting atomics."""
        return self.alpha.subject

    @property
    def predicate(self) -> AtomicType:
        """The shared predicate type of the two conflicting atomics."""
        return self.alpha.atomic_type

    def __str__(self) -> str:
        status = STRATEGY_LABELS[self.strategy]
        return (
            f"Conflict({self.subject!r} [{self.predicate.name}]: "
            f"{self.alpha.object_!r} vs {self.beta.object_!r}, "
            f"status={status})"
        )

    def __repr__(self) -> str:
        return (
            f"Conflict(subject={self.subject!r}, "
            f"predicate={self.predicate.name}, "
            f"alpha={self.alpha.guid[:8]}..., "
            f"beta={self.beta.guid[:8]}..., "
            f"resolved={self.is_resolved})"
        )


# ─────────────────────────────────────────────────────────────────────────────
# ConflictDetector
# ─────────────────────────────────────────────────────────────────────────────

class ConflictDetector:
    """Identifies semantic conflicts in a collection of active atomics.

    This is the pure-detection layer.  Resolution is handled by the
    DeliberativeProcess in deliberative.py.

    Example
    -------
    >>> cd = ConflictDetector()
    >>> conflicts = cd.scan(metagraph.get_active_atomics())
    >>> for c in conflicts:
    ...     print(c)
    """

    def scan(self, atomics: list[LanguageAtomic]) -> list[Conflict]:
        """Scan a list of active atomics and return all detected conflicts.

        Two atomics conflict when they share the same subject and atomic_type
        but differ in their object.  Context-scoped atomics (those with a
        non-None context field) are compared only within the same context.
        """
        conflicts: list[Conflict] = []
        n = len(atomics)
        for i in range(n):
            for j in range(i + 1, n):
                a, b = atomics[i], atomics[j]
                if self._are_conflicting(a, b):
                    conflicts.append(Conflict(alpha=a, beta=b))
        return conflicts

    @staticmethod
    def _are_conflicting(a: LanguageAtomic, b: LanguageAtomic) -> bool:
        """Return True iff a and b constitute a semantic conflict."""
        if a.subject != b.subject:
            return False
        if a.atomic_type != b.atomic_type:
            return False
        if a.object_ == b.object_:
            return False
        # Context-scoped atomics do not conflict with atomics in other contexts
        if a.context is not None and b.context is not None and a.context != b.context:
            return False
        return True
