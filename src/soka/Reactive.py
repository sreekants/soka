#!/usr/bin/env python3
# soka/reactive.py
# ReactiveProcess κ — fast, synchronous knowledge ingestion.
#
# The reactive process is the first of SOKA's two cognitive processes
# (Section 5.1 of the paper).  It handles incoming information with low
# latency: validate, deduplicate, persist, and flag conflicts for the
# deliberative tier.
#
# κ accepts a stream of LanguageAtomics and returns an IngestResult that
# records what was added, what was a duplicate, and what conflicts were raised.

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from soka.LinguaPrimae import AtomicType, LanguageAtomic, _now_iso
from soka.Metagraph import Metagraph
from soka.Conflict import Conflict, ConflictDetector


# ─────────────────────────────────────────────────────────────────────────────
# IngestResult
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class IngestResult:
    """Summary of a single ingest operation.

    Attributes
    ----------
    atomic      : The LanguageAtomic that was processed.
    node_id     : Arc-node vertex id of the persisted atomic, or None if skipped.
    is_new      : True if the atomic was newly inserted (False = duplicate).
    conflicts   : Any conflicts detected as a result of this ingestion.
    timestamp   : ISO-8601 wall-clock time of ingestion.
    """
    atomic     : LanguageAtomic
    node_id    : Optional[int]
    is_new     : bool
    conflicts  : list[Conflict]       = field(default_factory=list)
    timestamp  : str                  = field(default_factory=_now_iso)

    def __str__(self) -> str:
        status = "new" if self.is_new else "duplicate"
        nc = len(self.conflicts)
        conflict_str = f", {nc} conflict(s)" if nc else ""
        return (
            f"IngestResult({status}, node_id={self.node_id}"
            f"{conflict_str}): {self.atomic}"
        )


# ─────────────────────────────────────────────────────────────────────────────
# ReactiveProcess
# ─────────────────────────────────────────────────────────────────────────────

class ReactiveProcess:
    """The reactive process κ of a SOKA instance.

    Responsibilities
    ----------------
    1. **Validate** — ensure the incoming atomic is well-formed.
    2. **Deduplicate** — skip atomics whose (subject, type, object) triple is
       already active in the graph.
    3. **Persist** — call Metagraph.add_atomic() for genuinely new knowledge.
    4. **Detect** — run ConflictDetector on the updated active set and return
       any new conflicts to the caller (typically the DeliberativeProcess).

    Parameters
    ----------
    metagraph   : An open Metagraph instance.
    min_confidence : Atomics below this threshold are rejected at ingestion.

    Example
    -------
    >>> mg = Metagraph("soka/data/graph.s3db", "demo")
    >>> kappa = ReactiveProcess(mg)
    >>> result = kappa.ingest(LanguageAtomic("Pluto", AtomicType.CLASSIFICATION, "Planet"))
    >>> print(result)
    """

    def __init__(
        self,
        metagraph: Metagraph,
        min_confidence: float = 0.0,
    ) -> None:
        self.metagraph      = metagraph
        self.min_confidence = min_confidence
        self._detector      = ConflictDetector()

    # ── Public API ────────────────────────────────────────────────────────────

    def ingest(self, atomic: LanguageAtomic) -> IngestResult:
        """Process a single incoming LanguageAtomic.

        Returns an IngestResult describing what happened.  Any conflicts
        detected should be forwarded to a DeliberativeProcess for resolution.
        """
        # 1. Validate
        error = self._validate(atomic)
        if error:
            raise ValueError(f"Atomic failed validation: {error}\n  {atomic}")

        # 2. Deduplicate — check whether an identical triple is already active
        active = self.metagraph.get_active_atomics(
            subject=atomic.subject,
            atomic_type=atomic.atomic_type,
        )
        for existing in active:
            if existing.object_ == atomic.object_:
                return IngestResult(
                    atomic=atomic,
                    node_id=None,
                    is_new=False,
                    conflicts=[],
                )

        # 3. Persist
        node_id = self.metagraph.add_atomic(atomic)

        # 4. Detect conflicts in the updated active set for this subject+type
        updated_active = self.metagraph.get_active_atomics(
            subject=atomic.subject,
            atomic_type=atomic.atomic_type,
        )
        conflicts = self._detector.scan(updated_active)

        return IngestResult(
            atomic=atomic,
            node_id=node_id,
            is_new=True,
            conflicts=conflicts,
        )

    def ingest_batch(
        self, atomics: list[LanguageAtomic]
    ) -> list[IngestResult]:
        """Ingest a sequence of atomics and return one result per atomic."""
        return [self.ingest(a) for a in atomics]

    # ── Validation ────────────────────────────────────────────────────────────

    def _validate(self, atomic: LanguageAtomic) -> Optional[str]:
        """Return an error string if the atomic is invalid, else None."""
        if not atomic.subject or not atomic.subject.strip():
            return "subject must be a non-empty string"
        if not atomic.object_ or not atomic.object_.strip():
            return "object must be a non-empty string"
        if not (0.0 <= atomic.confidence <= 1.0):
            return f"confidence {atomic.confidence!r} must be in [0.0, 1.0]"
        if atomic.confidence < self.min_confidence:
            return (
                f"confidence {atomic.confidence:.2f} below "
                f"threshold {self.min_confidence:.2f}"
            )
        return None
