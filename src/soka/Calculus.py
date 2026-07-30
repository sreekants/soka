#!/usr/bin/env python3
# soka/knowledge/Calculus.py
# The Concept Calculus — the 21 production rules of CALCULUS.md / paper App. C.
#
# Each rule composes two lingua-primae facts that share a vertex and abduces /
# deduces / induces a third.  The calculus runs over an in-memory Conception
# (canonical encoding: arc types 10..70, vertex kinds 10..80); every firing
# carries its derivation (the witnesses that licensed it), so results are
# auditable exactly as the paper requires (§6.3).
#
# Two regimes (§6.7):
#   fit(θ)   — one pass over the base facts.
#   bind(θ)  — abduced meta-concepts re-enter the pool and the rules re-fire
#              toward closure (App. A `Closure`), bounded by max_passes.
#
# Inference mode governs the support threshold: Deductive rules fire on a single
# witness (θ=1); Inductive / Abductive rules require a pattern (θ, default 3).

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from typing import Optional

from soka.Concept import Concept
from soka.Conception import Conception
from soka.types import (
    ATTRIBUTION, CLASSIFICATION, RELATION, COLLECTION,
    DENOTATION, OPERATION, TRANSITION,
)

# Metaclass concept names produced by the reification rules (17/18).
RELATION_CLASS = "Relation"
OPERATION_CLASS = "Operation"

# Human labels for the output primitive of a firing.
_PRIM_LABEL = {
    ATTRIBUTION: "has", CLASSIFICATION: "isa", RELATION: "rel",
    COLLECTION: "coll", DENOTATION: "den", OPERATION: "op", TRANSITION: "cause",
}

_WITNESS_CAP = 8   # keep a small witness sample per firing (derivation)


@dataclass
class Firing:
    """One abduced/deduced/induced fact together with its derivation."""
    rule: str            # e.g. "R12 Shared-Property Similarity"
    mode: str            # 'D' | 'I' | 'A'
    output: int          # output arc primitive (10..70)
    a: str               # output subject name
    b: str               # output object name
    support: int         # number of distinct witnesses
    witnesses: list = field(default_factory=list)

    def __str__(self) -> str:
        p = _PRIM_LABEL.get(self.output, self.output)
        via = f"  via {{{', '.join(map(str, self.witnesses))}}}" if self.witnesses else ""
        return f"[{self.rule}] {p}({self.a}, {self.b})  support={self.support}{via}"


class Calculus:
    """Runs the 21-rule concept calculus over a Conception."""

    def __init__(self, conception: Conception):
        self.g = conception
        self._reindex()

    # ── indexing ──────────────────────────────────────────────────────────────
    def _reindex(self) -> None:
        self.by_type: dict[int, list] = defaultdict(list)
        self._id2name: dict[int, str] = {}
        for v in self.g.vertices.values():
            self._id2name[v.id] = v.name
            for a in v.arcs:
                self.by_type[a.type].append(a)

    # ── join engines ──────────────────────────────────────────────────────────
    def _group(self, arc_type: int, by: str) -> dict:
        """Group arcs of a type by 'subject' (start) or 'object' (end);
        return {key_id: {member_id: member_name}} where member is the *other*
        endpoint."""
        groups: dict[int, dict[int, str]] = defaultdict(dict)
        for a in self.by_type.get(arc_type, ()):
            if by == "subject":
                groups[a.start.id][a.end.id] = a.end.name
            else:  # object
                groups[a.end.id][a.start.id] = a.start.name
        return groups

    def _agg(self, arc_type: int, by: str, rule: str, mode: str,
             out: int, min_support: int) -> list[Firing]:
        """Pair-and-count: within each group, every unordered member pair is a
        candidate; support = number of groups (witnesses) that back the pair."""
        pair_count: dict[tuple, int] = defaultdict(int)
        pair_wit: dict[tuple, list] = defaultdict(list)
        pair_name: dict[tuple, tuple] = {}

        # witness name for a group key (the shared vertex)
        for gid, members in self._group(arc_type, by).items():
            wname = self._name(gid)
            items = sorted(members.items())          # by member id (stable a<b)
            for (ia, na), (ib, nb) in combinations(items, 2):
                key = (ia, ib)
                pair_count[key] += 1
                if len(pair_wit[key]) < _WITNESS_CAP:
                    pair_wit[key].append(wname)
                pair_name[key] = (na, nb)

        firings = []
        for key, count in pair_count.items():
            if count < min_support:
                continue
            na, nb = pair_name[key]
            firings.append(Firing(rule, mode, out, na, nb, count, pair_wit[key]))
        return firings

    def _chain(self, p_type, q_type, rule, mode, out, min_support,
               out_from="p.start", out_type=None) -> list[Firing]:
        """Chain join p.end == q.start.  ``q_type=None`` matches any type
        (used by Identity Substitution)."""
        q_by_start: dict[int, list] = defaultdict(list)
        q_pool = self.by_type.get(q_type, ()) if q_type is not None else \
            [a for arcs in self.by_type.values() for a in arcs]
        for a in q_pool:
            q_by_start[a.start.id].append(a)

        counts: dict[tuple, int] = defaultdict(int)
        names: dict[tuple, tuple] = {}
        otype: dict[tuple, int] = {}
        for p in self.by_type.get(p_type, ()):
            for q in q_by_start.get(p.end.id, ()):
                if q is p:
                    continue
                src = p.anchor if out_from == "p.anchor" else p.start
                if src is None:
                    continue
                key = (src.id, q.end.id)
                counts[key] += 1
                names[key] = (src.name, q.end.name)
                otype[key] = q.type if out_type == "q" else out
        firings = []
        for key, count in counts.items():
            if count < min_support:
                continue
            na, nb = names[key]
            firings.append(Firing(rule, mode, otype[key], na, nb, count, []))
        return firings

    def _cross_subject(self, p_type, q_type, rule, mode, out, min_support) -> list[Firing]:
        """Subject join p.start == q.start, lifting to (p.end, q.end)."""
        p_by_subj: dict[int, list] = defaultdict(list)
        for a in self.by_type.get(p_type, ()):
            p_by_subj[a.start.id].append(a)

        counts: dict[tuple, int] = defaultdict(int)
        wit: dict[tuple, list] = defaultdict(list)
        names: dict[tuple, tuple] = {}
        for q in self.by_type.get(q_type, ()):
            for p in p_by_subj.get(q.start.id, ()):
                key = (p.end.id, q.end.id)
                counts[key] += 1
                if len(wit[key]) < _WITNESS_CAP:
                    wit[key].append(q.start.name)
                names[key] = (p.end.name, q.end.name)
        firings = []
        for key, count in counts.items():
            if count < min_support:
                continue
            na, nb = names[key]
            firings.append(Firing(rule, mode, out, na, nb, count, wit[key]))
        return firings

    def _identity_from_similarity(self, min_support: int) -> list[Firing]:
        """Rule 21 — the limit of Rule 12.  Support counts *shared-attribute
        witnesses*: for each shared property p, the product of the two entities'
        arc multiplicities on p (so Victor×7 and Frankenstein×4 on ``dear`` gives
        the paper's 28).  Strong enough support abduces identity."""
        prop_holders: dict[int, dict[int, int]] = defaultdict(lambda: defaultdict(int))
        for a in self.by_type.get(ATTRIBUTION, ()):
            prop_holders[a.end.id][a.start.id] += 1

        pair_support: dict[tuple, int] = defaultdict(int)
        pair_wit: dict[tuple, list] = defaultdict(list)
        for pid, holders in prop_holders.items():
            pname = self._name(pid)
            for (ia, ca), (ib, cb) in combinations(sorted(holders.items()), 2):
                key = (ia, ib)
                pair_support[key] += ca * cb
                if len(pair_wit[key]) < _WITNESS_CAP:
                    pair_wit[key].append(pname)

        firings = []
        for (ia, ib), sup in pair_support.items():
            if sup < min_support:
                continue
            firings.append(Firing("R21 Identity from Similarity", "A", DENOTATION,
                                  self._name(ia), self._name(ib), sup, pair_wit[(ia, ib)]))
        return firings

    def _anchor(self, arc_type, rule, out_class, min_support) -> list[Firing]:
        """Reify a recurring anchor concept into a class (Rules 17/18)."""
        groups: dict[int, list] = defaultdict(list)
        for a in self.by_type.get(arc_type, ()):
            if a.anchor is not None:
                groups[a.anchor.id].append(a)
        firings = []
        for aid, arcs in groups.items():
            if len(arcs) < min_support:
                continue
            firings.append(Firing(rule, "I", CLASSIFICATION,
                                  self._name(aid), out_class, len(arcs), []))
        return firings

    def _name(self, vid: int) -> str:
        return self._id2name.get(vid, str(vid))

    # ── the 21 rules ──────────────────────────────────────────────────────────
    def fit(self, theta: int = 3, theta_identity: int = 5) -> list[Firing]:
        """One pass of the calculus.  *theta* is the pattern threshold for
        inductive/abductive rules; deductive rules fire on a single witness."""
        D, I, A = 1, theta, theta          # deductive fires at 1
        out: list[Firing] = []

        # Family I — Identity
        out += self._chain(DENOTATION, None, "R1 Identity Substitution", "D",
                           0, D, out_type="q")
        out += self._chain(DENOTATION, DENOTATION, "R2 Denotation Transitivity", "D", DENOTATION, D)
        # Family II — Hierarchy (chain)
        out += self._chain(CLASSIFICATION, CLASSIFICATION, "R3 Subsumption", "D", CLASSIFICATION, D)
        out += self._chain(CLASSIFICATION, ATTRIBUTION, "R4 Inheritance", "D", ATTRIBUTION, D)
        out += self._chain(COLLECTION, COLLECTION, "R5 Collection Nesting", "D", COLLECTION, D)
        out += self._chain(TRANSITION, TRANSITION, "R6 Causal Transitivity", "D", TRANSITION, D)
        # Family III — Generalization (subject; induction)
        out += self._cross_subject(CLASSIFICATION, ATTRIBUTION, "R7 Class Attribution", "I", ATTRIBUTION, I)
        out += self._cross_subject(CLASSIFICATION, RELATION, "R8 Class Relation", "I", RELATION, I)
        out += self._cross_subject(CLASSIFICATION, TRANSITION, "R9 Class Causation", "I", TRANSITION, I)
        # Family IV — Association (abduction)
        out += self._agg(CLASSIFICATION, "subject", "R10 Class Identification", "A", DENOTATION, A)
        out += self._agg(ATTRIBUTION, "subject", "R11 Property Association", "A", RELATION, A)
        out += self._agg(ATTRIBUTION, "object", "R12 Shared-Property Similarity", "A", RELATION, A)
        out += self._agg(CLASSIFICATION, "object", "R13 Sibling Similarity", "A", RELATION, A)
        out += self._agg(TRANSITION, "subject", "R14 Common Cause", "A", RELATION, A)
        out += self._agg(TRANSITION, "object", "R15 Convergent Cause", "A", RELATION, A)
        out += self._agg(COLLECTION, "object", "R16 Co-membership", "A", RELATION, A)
        # Family V — Reification (anchor; induction)
        out += self._anchor(RELATION, "R17 Relation Schema", RELATION_CLASS, theta)
        out += self._anchor(OPERATION, "R18 Operation Schema", OPERATION_CLASS, theta)
        # Family VI — Operation / Transition composition
        out += self._chain(OPERATION, CLASSIFICATION, "R19 Operation Typing", "D", OPERATION, D)
        out += self._chain(OPERATION, TRANSITION, "R20 Operation Consequence", "A", TRANSITION, A,
                           out_from="p.anchor")
        out += self._identity_from_similarity(max(theta_identity, theta))
        return out

    def bind(self, theta: int = 3, max_passes: int = 3,
             theta_identity: int = 5) -> list[Firing]:
        """Repeatedly fit, feeding abduced facts back in, toward closure.

        Bounded by *max_passes*.  Returns the cumulative distinct firings.
        """
        seen: set[tuple] = set()
        cumulative: list[Firing] = []
        for _ in range(max_passes):
            new_arcs = 0
            for f in self.fit(theta, theta_identity):
                sig = (f.output, f.a, f.b)
                if sig in seen:
                    continue
                seen.add(sig)
                cumulative.append(f)
                # materialise the abduced fact so it can join in the next pass
                if self.g.get_vertex(f.a) is None:
                    self.g.add(Concept(f.a))
                if self.g.get_vertex(f.b) is None:
                    self.g.add(Concept(f.b))
                if self.g.join(f.a, f.b, name=_PRIM_LABEL.get(f.output, ""),
                               type=f.output) is not None:
                    new_arcs += 1
            self._reindex()
            if new_arcs == 0:
                break
        return cumulative
