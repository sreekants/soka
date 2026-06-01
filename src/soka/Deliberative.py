#!/usr/bin/env python3
# soka/deliberative.py
# DeliberativeProcess Δ — slow, reflective conflict resolution and abstraction.
#
# The deliberative process is the second of SOKA's two cognitive processes
# (Section 5.2 of the paper).  It receives conflicts surfaced by the reactive
# process and applies a resolution strategy:
#
#   1. Confidence arbitration  — prefer the atomic with the higher score.
#   2. Recency arbitration     — prefer the more recently asserted atomic.
#   3. Context scoping         — both valid; assign distinct context labels.
#   4. Abstraction generation  — supersede both; assert a more general atomic.
#
# The process also implements the *Δ-abstraction* step (Section 5.2.3): when
# two conflicting classification atomics exist, it can generate a disjunction
# label (e.g. "Planet-or-DwarfPlanet") as a placeholder for a richer ontology.

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from soka.LinguaPrimae import AtomicType, LanguageAtomic, _now_iso
from soka.Metagraph import Metagraph
from soka.Conflict import Conflict, ConflictDetector, ResolutionStrategy


# ─────────────────────────────────────────────────────────────────────────────
# ResolutionReport
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ResolutionReport:
    """The outcome of a single conflict-resolution cycle.

    Attributes
    ----------
    conflict        : The Conflict that was processed.
    strategy        : The ResolutionStrategy that was applied.
    winner          : The LanguageAtomic retained (if any), or None.
    abstraction     : A newly generated atomic (if strategy=ABSTRACTION), or None.
    notes           : Human-readable explanation.
    """
    conflict    : Conflict
    strategy    : ResolutionStrategy
    winner      : Optional[LanguageAtomic] = None
    abstraction : Optional[LanguageAtomic] = None
    notes       : str = ""

    def __str__(self) -> str:
        strat = conflict_strategy_label(self.strategy)
        w = self.winner.object_ if self.winner else "—"
        return (
            f"Resolution({self.conflict.subject!r}, strategy={strat}, "
            f"winner={w!r}): {self.notes}"
        )


def conflict_strategy_label(s: ResolutionStrategy) -> str:
    return {
        ResolutionStrategy.CONFIDENCE_WIN: "confidence_win",
        ResolutionStrategy.RECENCY_WIN:    "recency_win",
        ResolutionStrategy.CONTEXT_SCOPE:  "context_scope",
        ResolutionStrategy.ABSTRACTION:    "abstraction",
        ResolutionStrategy.MANUAL:         "manual",
        ResolutionStrategy.UNRESOLVED:     "unresolved",
    }[s]


# ─────────────────────────────────────────────────────────────────────────────
# DeliberativeProcess
# ─────────────────────────────────────────────────────────────────────────────

class DeliberativeProcess:
    """The deliberative process Δ of a SOKA instance.

    Parameters
    ----------
    metagraph               : An open Metagraph instance.
    confidence_threshold    : Minimum confidence gap for CONFIDENCE_WIN to fire.
    abstraction_separator   : String used to join two object labels when
                              forming a Δ-abstraction (e.g. "or").
    prefer_recency          : If True (default), fall back to RECENCY_WIN when
                              confidence scores are too close.

    Example
    -------
    >>> delta = DeliberativeProcess(mg)
    >>> report = delta.resolve(conflict)
    >>> print(report)
    """

    def __init__(
        self,
        metagraph: Metagraph,
        confidence_threshold: float = 0.05,
        abstraction_separator: str = "-or-",
        prefer_recency: bool = True,
    ) -> None:
        self.metagraph            = metagraph
        self.confidence_threshold = confidence_threshold
        self.abstraction_sep      = abstraction_separator
        self.prefer_recency       = prefer_recency

    # ── Public API ────────────────────────────────────────────────────────────

    def resolve(self, conflict: Conflict) -> ResolutionReport:
        """Apply the best available resolution strategy to a conflict.

        Strategy selection order
        ------------------------
        1. CONFIDENCE_WIN  if |conf_α - conf_β| > threshold.
        2. RECENCY_WIN     if prefer_recency=True and one atomic is newer.
        3. ABSTRACTION     as a last-resort (only for CLASSIFICATION atomics).
        4. UNRESOLVED      if none of the above applies.
        """
        α, β = conflict.alpha, conflict.beta

        # ── Strategy 1: confidence arbitration ───────────────────────────────
        gap = abs(α.confidence - β.confidence)
        if gap > self.confidence_threshold:
            winner = α if α.confidence >= β.confidence else β
            loser  = β if winner is α else α
            self._retire(loser)
            report = ResolutionReport(
                conflict  = conflict,
                strategy  = ResolutionStrategy.CONFIDENCE_WIN,
                winner    = winner,
                notes     = (
                    f"Retained {winner.object_!r} (conf={winner.confidence:.2f}) "
                    f"over {loser.object_!r} (conf={loser.confidence:.2f}); "
                    f"gap={gap:.2f} > threshold={self.confidence_threshold:.2f}."
                ),
            )
            conflict.strategy    = ResolutionStrategy.CONFIDENCE_WIN
            conflict.winner_guid = winner.guid
            conflict.resolved_at = _now_iso()
            return report

        # ── Strategy 2: recency arbitration ──────────────────────────────────
        if self.prefer_recency:
            winner, loser = (
                (α, β) if α.valid_from >= β.valid_from else (β, α)
            )
            if winner.valid_from != loser.valid_from:
                self._retire(loser)
                report = ResolutionReport(
                    conflict = conflict,
                    strategy = ResolutionStrategy.RECENCY_WIN,
                    winner   = winner,
                    notes    = (
                        f"Retained {winner.object_!r} (asserted {winner.valid_from}) "
                        f"as more recent than {loser.object_!r} ({loser.valid_from})."
                    ),
                )
                conflict.strategy    = ResolutionStrategy.RECENCY_WIN
                conflict.winner_guid = winner.guid
                conflict.resolved_at = _now_iso()
                return report

        # ── Strategy 3: Δ-abstraction (classification conflicts only) ─────────
        if α.atomic_type == AtomicType.CLASSIFICATION:
            abstraction = self._generate_abstraction(α, β)
            new_node_id = self.metagraph.add_atomic(abstraction)
            self._retire(α)
            self._retire(β)
            report = ResolutionReport(
                conflict    = conflict,
                strategy    = ResolutionStrategy.ABSTRACTION,
                abstraction = abstraction,
                notes       = (
                    f"Both {α.object_!r} and {β.object_!r} superseded; "
                    f"generated abstraction {abstraction.object_!r} "
                    f"(node_id={new_node_id})."
                ),
            )
            conflict.strategy    = ResolutionStrategy.ABSTRACTION
            conflict.winner_guid = abstraction.guid
            conflict.resolved_at = _now_iso()
            return report

        # ── Fallthrough: unresolved ───────────────────────────────────────────
        return ResolutionReport(
            conflict = conflict,
            strategy = ResolutionStrategy.UNRESOLVED,
            notes    = (
                f"No automatic resolution found for {α.object_!r} vs "
                f"{β.object_!r}; manual review required."
            ),
        )

    def resolve_all(self, conflicts: list[Conflict]) -> list[ResolutionReport]:
        """Resolve a list of conflicts and return one report per conflict."""
        return [self.resolve(c) for c in conflicts]

    def run_full_cycle(self) -> list[ResolutionReport]:
        """Scan the entire metagraph for conflicts and resolve all of them.

        This implements the Δ-cycle described in Section 5.2 of the paper:
        detect → deliberate → update.  Returns the list of resolution reports.
        """
        detector  = ConflictDetector()
        active    = self.metagraph.get_active_atomics()
        conflicts = detector.scan(active)
        return self.resolve_all(conflicts)

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _retire(self, atomic: LanguageAtomic) -> None:
        """Mark an atomic as superseded (valid_until = now) in the metagraph."""
        node_id = self._node_id_for_guid(atomic.guid)
        if node_id is not None:
            self.metagraph._vprop_set(node_id, "soka.valid_until", _now_iso())

    def _node_id_for_guid(self, arc_guid: str) -> Optional[int]:
        c = self.metagraph.conn.cursor()
        c.execute(
            "SELECT anchor FROM arcs WHERE guid=? AND graph_id=?",
            (arc_guid, self.metagraph._graph_id),
        )
        row = c.fetchone()
        return row[0] if row else None

    def _generate_abstraction(
        self, α: LanguageAtomic, β: LanguageAtomic
    ) -> LanguageAtomic:
        """Create a Δ-abstraction atomic that subsumes α and β.

        The new object label is formed by joining the two object labels with
        the abstraction_separator (default "-or-"), e.g.:
            "Planet" + "DwarfPlanet"  →  "Planet-or-DwarfPlanet"

        Confidence is the mean of the two superseded atomics.
        Version is one greater than the maximum observed version.
        """
        labels = sorted([α.object_, β.object_])      # canonical order
        new_obj = self.abstraction_sep.join(labels)
        new_conf = round((α.confidence + β.confidence) / 2, 4)
        new_ver  = max(α.version, β.version) + 1

        return LanguageAtomic(
            subject     = α.subject,
            atomic_type = α.atomic_type,
            object_     = new_obj,
            confidence  = new_conf,
            version     = new_ver,
            context     = α.context,   # inherit context from α (if any)
        )
