#!/usr/bin/env python3
# soka/metagraph.py
# Metagraph — the persistent backbone of a SOKA knowledge store.
#
# The metagraph G_M = (V, E, φ) is a directed graph in which every edge is
# also addressable as a vertex, and φ(e) attaches a metadata *anchor* vertex to
# an edge (paper §5.2, Fig. 8).
#
# Encoding (Option C — see PLAN.A.md / CHANGELOG)
# ───────────────────────────────────────────────
#   vertices.type  →  VertexKind, a semantic concept kind (10..80).  There is no
#                     reserved "arc-node" kind: whether a concept is acting as an
#                     anchor is *inferred* (some arc's ``anchor`` points at it).
#   arcs.type      →  (AtomicType + 1) * 10  →  10..70.
#   arcs.anchor    →  the qualifier concept φ(e) (verb of a Relation, heuristic
#                     of an Operation), or NULL.
#
# Versioning & provenance
# ───────────────────────
#   Each atomic is its own arc (``atomic.guid == arcs.guid``).  Temporal /
#   epistemic metadata lives on the arc via the arc_* property tables:
#       arc_props        soka.valid_from, soka.valid_until, soka.supersedes,
#                        soka.context
#       arc_float_props  soka.confidence
#       arc_int_props    soka.version
#   An atomic is *active* while its arc has no soka.valid_until.  A new version
#   is a new arc whose soka.supersedes points at the retired arc's guid.

from __future__ import annotations

import sqlite3
from itertools import combinations
from typing import Optional

from utilities.GraphDatabase import GraphDatabase, Vertex, Arc
from soka.LinguaPrimae import (
    AtomicType, LanguageAtomic, _now_iso, arc_type, atomic_of,
)

# Default vertex kinds for SOKA-native writes (mirror soka.types.VertexKind
# without importing it here): ENTITY=10, RELATION=80.
ENTITY_KIND = 10
QUALIFIER_KIND = 80

# The valid canonical arc types (10..70).  Queries ignore any other arc types
# (e.g. foreign / orphan rows sharing the database) so reconstruction is safe.
_VALID_ARC_TYPES = tuple(arc_type(a) for a in AtomicType)
_ARC_TYPE_IN = "(" + ",".join(str(t) for t in _VALID_ARC_TYPES) + ")"


class Metagraph:
    """Persistent SOKA metagraph backed by a SQLite database.

    Parameters
    ----------
    db_path     : Filesystem path to the SQLite database file.
    graph_name  : Logical name of the SOKA graph.  Created automatically
                  if it does not yet exist.

    Example
    -------
    >>> mg = Metagraph("soka/data/graph.s3db", "demo")
    >>> a  = LanguageAtomic("Pluto", AtomicType.CLASSIFICATION, "Planet")
    >>> arc_id = mg.add_atomic(a)
    """

    def __init__(self, db_path: str, graph_name: str = "soka") -> None:
        self.db_path    = db_path
        self.graph_name = graph_name

        # ORM layer — used for all writes
        self._gdb = GraphDatabase(db_path)
        if not self._gdb.open(graph_name):
            self._gdb.create(graph_name, graph_type=0,
                             description=f"SOKA metagraph: {graph_name}")

        # Dedicated connection for raw SQL reads (JOINs, history queries)
        self.conn = sqlite3.connect(db_path)



    # ── Convenience properties ────────────────────────────────────────────────

    @property
    def graph(self):
        return self._gdb
    
    @property
    def _graph_id(self) -> int:
        return self._gdb.graph_id

    # ── Graph lifecycle ───────────────────────────────────────────────────────

    def close(self) -> None:
        """Release the read connection."""
        self.conn.close()

    def __enter__(self) -> "Metagraph":
        return self

    def __exit__(self, *_) -> None:
        self.close()

    # ── Concept vertices ──────────────────────────────────────────────────────

    def get_or_add_concept(self, name: str, kind: int = ENTITY_KIND) -> Vertex:
        """Return the Vertex for a named concept, creating it (with *kind*) if
        absent.  An existing concept keeps its stored kind."""
        return self._gdb.get_vertex_by_name(
            name, vert_type=int(kind), auto_add=True
        )

    # ── Atomic persistence ────────────────────────────────────────────────────

    def add_atomic(self, atomic: LanguageAtomic,
                   qualifier: Optional[str] = None) -> int:
        """Persist a LanguageAtomic as a new arc and return the arc id.

        Pipeline
        --------
        1. Ensure subject / object concept-vertices exist.
        2. If a *qualifier* is given, ensure its concept exists and use it as the
           arc anchor φ(e).
        3. Insert a fresh arc for the triple (one arc per version) with the
           canonical arc type and guid = atomic.guid.
        4. Store SOKA metadata on the arc via the arc_* property tables.
        """
        s_vert = self.get_or_add_concept(atomic.subject)
        o_vert = self.get_or_add_concept(atomic.object_)

        anchor_id = None
        if qualifier:
            anchor_id = self.get_or_add_concept(qualifier, kind=QUALIFIER_KIND).id

        arc_id = self._insert_arc(
            s_id     = s_vert.id,
            o_id     = o_vert.id,
            arc_type_value = arc_type(atomic.atomic_type),
            guid     = atomic.guid,
            name     = atomic.label,
            weight   = atomic.confidence,
            anchor   = anchor_id,
        )

        # SOKA metadata on the arc (→ arc_* property tables)
        arc = self._gdb.get_arc(arc_id)
        arc['soka.valid_from']        = atomic.valid_from
        if atomic.valid_until:
            arc['soka.valid_until']   = atomic.valid_until
        if atomic.supersedes:
            arc['soka.supersedes']    = atomic.supersedes
        if atomic.context:
            arc['soka.context']       = atomic.context
        arc['soka.confidence:float']  = atomic.confidence
        arc['soka.version:int']       = atomic.version

        return arc_id

    def _insert_arc(
        self,
        s_id: int, o_id: int,
        arc_type_value: int, guid: str, name: str, weight: float,
        anchor: Optional[int],
    ) -> int:
        """Insert a new arc row (always — one arc per atomic/version) and return
        its id.  Uses the public GraphDatabase table accessor so ``utilities``
        is untouched; unlike ``GraphDatabase.join`` this never deduplicates."""
        values = {
            "graph_id": self._graph_id,
            "guid":     guid,
            "name":     name,
            "type":     arc_type_value,
            "start":    s_id,
            "end":      o_id,
            "weight":   weight,
        }
        if anchor is not None:
            values["anchor"] = anchor
        return self._gdb["arcs"].add(values)

    # ── Versioning ────────────────────────────────────────────────────────────

    def retire(self, guid: str) -> bool:
        """Stamp ``soka.valid_until`` on the arc identified by *guid* (= the
        atomic's guid).  Returns False if no such arc exists."""
        c = self.conn.cursor()
        c.execute(
            "SELECT id FROM arcs WHERE guid=? AND graph_id=?",
            (guid, self._graph_id),
        )
        row = c.fetchone()
        if row is None:
            return False
        self._aprop_set(row[0], "soka.valid_until", _now_iso())
        return True

    def supersede(self, old_guid: str, new_atomic: LanguageAtomic) -> int:
        """Retire the atomic identified by *old_guid* and persist *new_atomic*
        in its place (with ``supersedes`` pointing at *old_guid*).

        Returns the arc id of the newly created atomic.
        """
        if not self.retire(old_guid):
            raise KeyError(
                f"No atomic with guid {old_guid!r} in graph {self.graph_name!r}"
            )
        new_atomic.supersedes = old_guid
        return self.add_atomic(new_atomic)

    # ── Queries ───────────────────────────────────────────────────────────────

    def get_active_atomics(
        self,
        subject: Optional[str] = None,
        atomic_type: Optional[AtomicType] = None,
    ) -> list[LanguageAtomic]:
        """Return active atomics, optionally filtered by subject and/or type.

        An atomic is *active* when its arc has no ``soka.valid_until`` entry.
        """
        c = self.conn.cursor()
        sql = """
            SELECT a.id, a.type, a.start, a.end, a.anchor, a.weight, a.guid
            FROM   arcs a
            JOIN   vertices v_s ON v_s.id = a.start
            WHERE  a.graph_id = ?
              AND  a.type IN """ + _ARC_TYPE_IN + """
              AND  NOT EXISTS (
                       SELECT 1 FROM arc_props ap
                       WHERE  ap.arc_id = a.id
                         AND  ap.name = 'soka.valid_until'
                   )
        """
        params: list = [self._graph_id]

        if subject is not None:
            sql += " AND v_s.name = ?"
            params.append(subject)
        if atomic_type is not None:
            sql += " AND a.type = ?"
            params.append(arc_type(atomic_type))

        c.execute(sql, params)
        col_names = [d[0] for d in c.description]
        return [self._row_to_atomic(dict(zip(col_names, r)))
                for r in c.fetchall()]

    def get_concept_history(self, subject: str) -> list[LanguageAtomic]:
        """Return all atomics (active + superseded) for a subject, newest first."""
        c = self.conn.cursor()
        c.execute(
            """
            SELECT a.id, a.type, a.start, a.end, a.anchor, a.weight, a.guid
            FROM   arcs a
            JOIN   vertices v_s ON v_s.id = a.start
            WHERE  a.graph_id = ? AND v_s.name = ?
              AND  a.type IN """ + _ARC_TYPE_IN + """
            """,
            (self._graph_id, subject),
        )
        col_names = [d[0] for d in c.description]
        atomics = [self._row_to_atomic(dict(zip(col_names, r)))
                   for r in c.fetchall()]
        atomics.sort(key=lambda a: a.valid_from, reverse=True)
        return atomics

    def detect_conflicts(self) -> list[tuple[LanguageAtomic, LanguageAtomic]]:
        """Return pairs of active atomics that contradict each other."""
        active = self.get_active_atomics()
        return [
            (a, b)
            for a, b in combinations(active, 2)
            if (a.subject == b.subject
                and a.atomic_type == b.atomic_type
                and a.object_ != b.object_)
        ]

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _aprop_set(self, arc_id: int, name: str, value: str) -> None:
        """Write a string property on an arc (→ arc_props)."""
        self._gdb.get_arc(arc_id)[name] = value

    def _aprop_get(self, arc_id: int, name: str) -> Optional[str]:
        c = self.conn.cursor()
        c.execute(
            "SELECT value FROM arc_props WHERE arc_id=? AND name=?",
            (arc_id, name),
        )
        row = c.fetchone()
        return row[0] if row else None

    def _aflt_get(self, arc_id: int, name: str) -> Optional[float]:
        c = self.conn.cursor()
        c.execute(
            "SELECT value FROM arc_float_props WHERE arc_id=? AND name=?",
            (arc_id, name),
        )
        row = c.fetchone()
        return row[0] if row else None

    def _aint_get(self, arc_id: int, name: str) -> Optional[int]:
        c = self.conn.cursor()
        c.execute(
            "SELECT value FROM arc_int_props WHERE arc_id=? AND name=?",
            (arc_id, name),
        )
        row = c.fetchone()
        return row[0] if row else None

    def _row_to_atomic(self, d: dict) -> LanguageAtomic:
        """Reconstruct a LanguageAtomic from an arc query row.  The version guid
        is the arc's own guid; temporal metadata is read from the arc_* tables."""
        arc_id = d["id"]
        c = self.conn.cursor()
        c.execute("SELECT name FROM vertices WHERE id=?", (d["start"],))
        subj = c.fetchone()[0]
        c.execute("SELECT name FROM vertices WHERE id=?", (d["end"],))
        obj = c.fetchone()[0]

        return LanguageAtomic(
            subject     = subj,
            atomic_type = atomic_of(d["type"]),
            object_     = obj,
            guid        = d["guid"],
            confidence  = self._aflt_get(arc_id, "soka.confidence")
                          or d["weight"] or 1.0,
            valid_from  = self._aprop_get(arc_id, "soka.valid_from")  or "",
            valid_until = self._aprop_get(arc_id, "soka.valid_until"),
            version     = self._aint_get(arc_id, "soka.version")     or 1,
            supersedes  = self._aprop_get(arc_id, "soka.supersedes"),
            context     = self._aprop_get(arc_id, "soka.context"),
        )

    # ── Representation ────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        c = self.conn.cursor()
        c.execute("SELECT count(id) FROM arcs WHERE graph_id=?",
                  (self._graph_id,))
        n_arcs = c.fetchone()[0]
        c.execute("SELECT count(id) FROM vertices WHERE graph_id=?",
                  (self._graph_id,))
        n_concepts = c.fetchone()[0]
        return (
            f"Metagraph(graph={self.graph_name!r}, "
            f"concepts={n_concepts}, atomics={n_arcs})"
        )
