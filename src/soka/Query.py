#!/usr/bin/env python3
# soka/query.py
# QueryEngine — temporal-aware querying over the SOKA metagraph.
#
# The query interface provides three views of knowledge:
#
#   present(subject)  — what is currently believed about a subject
#                       (active atomics only)
#   at(subject, t)    — what was believed at a given point in time
#   history(subject)  — the full provenance chain of belief about a subject
#
# All queries return LanguageAtomic objects so callers do not need to
# understand the underlying database schema.

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from soka.LinguaPrimae import AtomicType, LanguageAtomic
from soka.Metagraph import Metagraph


def _parse_iso(ts: str) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp to a timezone-aware datetime, or None."""
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts)
    except ValueError:
        return None


class QueryEngine:
    """Temporal-aware query interface for a SOKA metagraph.

    Parameters
    ----------
    metagraph : An open Metagraph instance.

    Example
    -------
    >>> qe = QueryEngine(mg)
    >>> for a in qe.present("Pluto"):
    ...     print(a)
    """

    def __init__(self, metagraph: Metagraph) -> None:
        self.mg = metagraph

    # ── Present-tense queries (active knowledge) ──────────────────────────────

    def present(
        self,
        subject: str,
        atomic_type: Optional[AtomicType] = None,
    ) -> list[LanguageAtomic]:
        """Return all currently active atomics for a subject.

        Parameters
        ----------
        subject     : The concept name to query.
        atomic_type : If given, restrict to one predicate type.
        """
        return self.mg.get_active_atomics(
            subject=subject, atomic_type=atomic_type
        )

    def current_object(
        self,
        subject: str,
        atomic_type: AtomicType,
    ) -> Optional[str]:
        """Return the object of the single active atomic for (subject, type).

        If more than one active atomic exists for the pair (indicating an
        unresolved conflict), returns the one with the highest confidence.
        Returns None if no active atomic matches.
        """
        active = self.mg.get_active_atomics(
            subject=subject, atomic_type=atomic_type
        )
        if not active:
            return None
        best = max(active, key=lambda a: a.confidence)
        return best.object_

    # ── Point-in-time queries ─────────────────────────────────────────────────

    def at(
        self,
        subject: str,
        timestamp: str,
        atomic_type: Optional[AtomicType] = None,
    ) -> list[LanguageAtomic]:
        """Return atomics that were active at a specific point in time.

        An atomic was active at time *t* if:
            valid_from  <= t < valid_until   (or valid_until is None)

        Parameters
        ----------
        subject     : The concept name to query.
        timestamp   : ISO-8601 string representing the query point in time.
        atomic_type : If given, restrict to one predicate type.
        """
        t = _parse_iso(timestamp)
        if t is None:
            raise ValueError(f"Cannot parse timestamp: {timestamp!r}")

        history = self.mg.get_concept_history(subject)
        result: list[LanguageAtomic] = []

        for a in history:
            if atomic_type is not None and a.atomic_type != atomic_type:
                continue
            start = _parse_iso(a.valid_from)
            end   = _parse_iso(a.valid_until) if a.valid_until else None

            if start is None:
                continue
            if start <= t and (end is None or t < end):
                result.append(a)

        return result

    # ── Provenance queries ────────────────────────────────────────────────────

    def history(
        self,
        subject: str,
        atomic_type: Optional[AtomicType] = None,
    ) -> list[LanguageAtomic]:
        """Return the full belief history for a subject, newest first.

        Parameters
        ----------
        subject     : The concept name to query.
        atomic_type : If given, restrict to one predicate type.
        """
        all_atomics = self.mg.get_concept_history(subject)
        if atomic_type is not None:
            all_atomics = [a for a in all_atomics if a.atomic_type == atomic_type]
        return all_atomics

    def provenance_chain(
        self,
        subject: str,
        atomic_type: AtomicType,
    ) -> list[LanguageAtomic]:
        """Return the versioning chain for (subject, type) ordered oldest to newest.

        Follows the *supersedes* links to reconstruct the causal sequence of
        belief changes — the living-knowledge audit trail.
        """
        atomics = self.history(subject, atomic_type)
        if not atomics:
            return []

        # Index by guid for O(1) link-following
        by_guid: dict[str, LanguageAtomic] = {a.guid: a for a in atomics}

        # Find roots (not superseded by anything in the set)
        superseded = {a.supersedes for a in atomics if a.supersedes}
        roots = [a for a in atomics if a.guid not in superseded]

        # Walk the supersedes chain from each root
        chain: list[LanguageAtomic] = []
        visited: set[str] = set()

        def _walk(a: LanguageAtomic) -> None:
            if a.guid in visited:
                return
            visited.add(a.guid)
            chain.append(a)
            successors = [x for x in atomics if x.supersedes == a.guid]
            for s in successors:
                _walk(s)

        for root in roots:
            _walk(root)

        # Present oldest-first by valid_from timestamp
        chain.sort(key=lambda a: a.valid_from)
        return chain

    # ── Summary helpers ───────────────────────────────────────────────────────

    def snapshot(self, subject: str) -> dict[str, str]:
        """Return a dict of {predicate_label: object} for all active atomics.

        Convenient for quick inspection — equivalent to "what does SOKA
        currently know about *subject*?"
        """
        active = self.present(subject)
        result: dict[str, str] = {}
        for a in active:
            key = a.label
            # If multiple actives share a predicate, comma-join the objects
            if key in result:
                result[key] += f", {a.object_}"
            else:
                result[key] = a.object_
        return result

    def __repr__(self) -> str:
        return f"QueryEngine(metagraph={self.mg!r})"
