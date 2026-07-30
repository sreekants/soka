#!/usr/bin/env python3
# soka/knowledge/Language.py
# Language — a convenience writer that injects sentence propositions into a
# metagraph as lingua-primae atomics.
#
# Ported from cor/knowledge/Language.py, adapted to SOKA (see PLAN.A.md §5):
#   * the prototype's Atomic enum (1..9) matched neither the extractor nor SOKA;
#     verbs now map to the canonical AtomicType.
#   * OF was defined twice and RELATES dropped its anchor; here each verb has a
#     single definition and RELATES / OPERATION carry their qualifier concept.
#
# Every proposition is written through Metagraph.add_atomic, so Language-authored
# facts are first-class, versioned living knowledge in the unified store, and
# read back into a Conception in canonical form (arc 10..70, vertex 10..80).

from __future__ import annotations

from typing import Optional

from soka.LinguaPrimae import AtomicType, LanguageAtomic
from soka.types import VertexKind


class Language:
    """Speak propositions into a Knowledge database."""

    def __init__(self, kb):
        self.kb = kb
        self.mg = kb.metagraph()

    # ── the seven primitives as verbs ─────────────────────────────────────────
    def HAS(self, entity: str, prop: str) -> int:
        """Attribution — *entity* has property *prop*.  ("Socrates is wise.")"""
        return self._emit(entity, AtomicType.ATTRIBUTION, prop,
                          obj_kind=VertexKind.PROPERTY)

    def IS_A(self, instance: str, cls: str) -> int:
        """Classification — *instance* is a *cls*.  ("Socrates is a man.")"""
        return self._emit(instance, AtomicType.CLASSIFICATION, cls,
                          obj_kind=VertexKind.CLASS)

    def RELATES(self, a: str, b: str, by: Optional[str] = None) -> int:
        """Relation — *a* relates *b*, qualified by *by*.  ("Plato taught-by Socrates.")"""
        return self._emit(a, AtomicType.RELATION, b,
                          qualifier=by, qualifier_kind=VertexKind.RELATION)

    def CONTAINS(self, collection: str, member: str) -> int:
        """Collection — *collection* contains *member*.  ("crew contains Quincey.")"""
        return self._emit(collection, AtomicType.COLLECTION, member,
                          subj_kind=VertexKind.COLLECTION)

    def IS(self, a: str, b: str) -> int:
        """Denotation — *a* is *b* (same referent).  ("Leonidas is King.")"""
        return self._emit(a, AtomicType.DENOTATION, b)

    def OPERATION(self, source: str, product: str, by: Optional[str] = None) -> int:
        """Operation — heuristic *by* produces *product* from *source*.  ("Wood → fire.")"""
        return self._emit(source, AtomicType.OPERATION, product,
                          qualifier=by, qualifier_kind=VertexKind.HEURISTIC)

    def TRANSITION(self, cause: str, effect: str) -> int:
        """Transition — *cause* causes *effect*.  ("Fire causes smoke.")"""
        return self._emit(cause, AtomicType.TRANSITION, effect,
                          subj_kind=VertexKind.EVENT, obj_kind=VertexKind.EVENT)

    CAUSES = TRANSITION

    # ── internals ─────────────────────────────────────────────────────────────
    def _emit(self, subject: str, atype: AtomicType, obj: str,
              qualifier: Optional[str] = None,
              subj_kind: VertexKind = VertexKind.ENTITY,
              obj_kind: VertexKind = VertexKind.ENTITY,
              qualifier_kind: VertexKind = VertexKind.RELATION) -> int:
        # Pre-create the endpoints with their semantic kinds; add_atomic then
        # reuses the existing vertices (keeping those kinds).
        self.mg.get_or_add_concept(subject, int(subj_kind))
        self.mg.get_or_add_concept(obj, int(obj_kind))
        if qualifier:
            self.mg.get_or_add_concept(qualifier, int(qualifier_kind))
        return self.mg.add_atomic(
            LanguageAtomic(subject, atype, obj), qualifier=qualifier
        )
