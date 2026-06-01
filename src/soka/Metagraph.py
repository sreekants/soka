#!/usr/bin/env python3
# soka/metagraph.py
# Metagraph — the persistent backbone of a SOKA knowledge store.
#
# The metagraph G_M = (V, E, φ) is a directed graph in which every edge is
# simultaneously addressable as a vertex (the "meta-" property).
#
# Write operations use the GraphDatabase ORM (Vertex / Arc objects).
# Complex multi-table read queries use a dedicated sqlite3 connection opened
# at construction time (GraphDatabase creates a new connection per table
# access and does not expose JOIN-capable query methods).
#
# Schema mapping
# ──────────────
#   vertices.type = 0  →  CONCEPT vertex  (a named knowledge entity)
#   vertices.type = 1  →  ARC_NODE vertex (the arc viewed as a node)
#   arcs.type     = 0–6 → AtomicType enum value
#   arcs.anchor        → vertex_id of the ARC_NODE vertex for that arc
#
# SOKA metadata lives on each ARC_NODE vertex via the *_props tables:
#   vertex_props        soka.valid_from, soka.valid_until, soka.supersedes,
#                       soka.context
#   vertex_float_props  soka.confidence   (via 'soka.confidence:float')
#   vertex_int_props    soka.version      (via 'soka.version:int')
#
# Version identity
# ────────────────
#   The LanguageAtomic.guid identifies a specific *version* of an assertion,
#   not the arc itself.  When a triple (subject, type, object) is superseded
#   by a new version with the same object, the underlying arc is reused but
#   a new ARC_NODE vertex is created.  The arc-node vertex's own guid (stored
#   in vertices.guid) is set to LanguageAtomic.guid so that provenance chains
#   can correctly distinguish versions even when they share an arc.
#
# Note on gdb.join() and arc-type uniqueness
# ──────────────────────────────────────────
#   GraphDatabase.join() checks for an existing arc by (start, end) only.
#   _create_arc() adds an arc_type filter to handle multiple AtomicTypes
#   between the same concept pair without modifying GraphDatabase.

from __future__ import annotations

import sqlite3
from itertools import combinations
from typing import Optional

from utilities.GraphDatabase import GraphDatabase, Vertex, Arc
from soka.LinguaPrimae import AtomicType, LanguageAtomic, _now_iso, _new_guid
# ─────────────────────────────────────────────────────────────────────────────
# Vertex-kind constants
# ─────────────────────────────────────────────────────────────────────────────

CONCEPT  = 0   # A named knowledge entity
ARC_NODE = 1   # The arc viewed as an addressable node (metagraph property)


# ─────────────────────────────────────────────────────────────────────────────
# Metagraph
# ─────────────────────────────────────────────────────────────────────────────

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
    >>> node_id = mg.add_atomic(a)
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

    def get_or_add_concept(self, name: str) -> Vertex:
        """Return the Vertex for a named concept, creating it if absent."""
        return self._gdb.get_vertex_by_name(
            name, vert_type=CONCEPT, auto_add=True
        )

    # ── Atomic persistence ────────────────────────────────────────────────────

    def add_atomic(self, atomic: LanguageAtomic) -> int:
        """Persist a LanguageAtomic and return the arc-node vertex id.

        Pipeline
        --------
        1. Ensure subject and object concept-vertices exist.
        2. Create (or retrieve) an arc for the triple (type-aware).
        3. Create an ARC_NODE vertex; its vertices.guid is set to
           atomic.guid so version identity is preserved across arc reuse.
        4. Wire arc.anchor ← arc-node vertex id.
        5. Store SOKA metadata on the arc-node via the Vertex property API.
        """
        s_vert = self.get_or_add_concept(atomic.subject)
        o_vert = self.get_or_add_concept(atomic.object_)

        # Step 2: arc (type-aware to avoid colliding inside gdb.join)
        arc = self._create_arc(
            s_id     = s_vert.id,
            o_id     = o_vert.id,
            arc_type = int(atomic.atomic_type),
            guid     = atomic.guid,
            name     = atomic.label,
            weight   = atomic.confidence,
        )

        # Step 3: arc-node vertex
        # vertices.guid is set to atomic.guid so that _row_to_atomic can
        # reconstruct the correct version guid even when the arc is reused.
        node_vert = self._gdb.add_vertex(
            f"arc:{atomic.guid[:8]}",
            vert_type = ARC_NODE,
            guid      = atomic.guid,
        )

        # Step 4: wire arc.anchor → arc-node
        arc.set_anchor(node_vert.id)

        # Step 5: SOKA metadata via Vertex.__setitem__ (→ *_props tables)
        node_vert['soka.valid_from']       = atomic.valid_from
        if atomic.valid_until:
            node_vert['soka.valid_until']  = atomic.valid_until
        if atomic.supersedes:
            node_vert['soka.supersedes']   = atomic.supersedes
        if atomic.context:
            node_vert['soka.context']      = atomic.context

        node_vert['soka.confidence:float'] = atomic.confidence
        node_vert['soka.version:int']      = atomic.version

        return node_vert.id

    def _create_arc(
        self,
        s_id: int, o_id: int,
        arc_type: int, guid: str, name: str, weight: float,
    ) -> Arc:
        """Type-aware arc creation.

        GraphDatabase.join() matches on (start, end) only.  This method
        adds an arc_type filter so two different AtomicTypes between the
        same concept pair each get their own arc.
        """
        c = self.conn.cursor()
        c.execute(
            "SELECT id FROM arcs "
            "WHERE graph_id=? AND start=? AND end=? AND type=?",
            (self._graph_id, s_id, o_id, arc_type),
        )
        row = c.fetchone()
        if row:
            return self._gdb.get_arc(row[0])

        return self._gdb.join(
            s_id, o_id,
            arc_type = arc_type,
            guid     = guid,
            name     = name,
            weight   = weight,
        )

    # ── Versioning ────────────────────────────────────────────────────────────

    def supersede(self, old_guid: str, new_atomic: LanguageAtomic) -> int:
        """Retire the atomic identified by *old_guid* and replace it.

        *old_guid* is the arc-node vertex guid (= the LanguageAtomic.guid of
        the version being retired), stored in vertices.guid.

        Stamps *soka.valid_until* on the old arc-node, then persists
        *new_atomic* with its *supersedes* field pointing at *old_guid*.

        Returns the arc-node vertex id of the newly created atomic.
        """
        c = self.conn.cursor()
        # Look up the arc-node vertex by its guid (= old LanguageAtomic guid)
        c.execute(
            "SELECT id FROM vertices WHERE guid=? AND type=?",
            (old_guid, ARC_NODE),
        )
        row = c.fetchone()
        if row is None:
            raise KeyError(
                f"No arc-node with guid {old_guid!r} in graph {self.graph_name!r}"
            )
        old_node_id = row[0]

        # Retire via Vertex property API
        old_node = self._gdb.get_vertex(old_node_id)
        old_node['soka.valid_until'] = _now_iso()

        new_atomic.supersedes = old_guid
        return self.add_atomic(new_atomic)

    # ── Queries ───────────────────────────────────────────────────────────────

    def get_active_atomics(
        self,
        subject: Optional[str] = None,
        atomic_type: Optional[AtomicType] = None,
    ) -> list[LanguageAtomic]:
        """Return active atomics, optionally filtered by subject and/or type.

        An atomic is *active* when its arc-node vertex has no
        *soka.valid_until* entry in vertex_props.
        """
        c = self.conn.cursor()
        sql = """
            SELECT a.id, a.type, a.start, a.end, a.anchor, a.weight,
                   vn.guid AS node_guid
            FROM   arcs a
            JOIN   vertices v_s ON v_s.id = a.start
            JOIN   vertices vn  ON vn.id  = a.anchor
            WHERE  a.graph_id = ?
              AND  a.anchor IS NOT NULL
              AND  NOT EXISTS (
                       SELECT 1 FROM vertex_props vp
                       WHERE  vp.vertex_id = a.anchor
                         AND  vp.name = 'soka.valid_until'
                   )
        """
        params: list = [self._graph_id]

        if subject is not None:
            sql += " AND v_s.name = ?"
            params.append(subject)
        if atomic_type is not None:
            sql += " AND a.type = ?"
            params.append(int(atomic_type))

        c.execute(sql, params)
        col_names = [d[0] for d in c.description]
        return [self._row_to_atomic(dict(zip(col_names, r)))
                for r in c.fetchall()]

    def get_concept_history(self, subject: str) -> list[LanguageAtomic]:
        """Return all atomics (active + superseded) for a subject, newest first."""
        c = self.conn.cursor()
        c.execute(
            """
            SELECT a.id, a.type, a.start, a.end, a.anchor, a.weight,
                   vn.guid AS node_guid
            FROM   arcs a
            JOIN   vertices v_s ON v_s.id = a.start
            JOIN   vertices vn  ON vn.id  = a.anchor
            WHERE  a.graph_id = ? AND v_s.name = ? AND a.anchor IS NOT NULL
            """,
            (self._graph_id, subject),
        )
        col_names = [d[0] for d in c.description]
        rows = [dict(zip(col_names, r)) for r in c.fetchall()]
        atomics = [self._row_to_atomic(r) for r in rows]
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

    def _vprop_set(self, vertex_id: int, name: str, value: str) -> None:
        """Write a string property via the Vertex ORM object."""
        self._gdb.get_vertex(vertex_id)[name] = value

    def _vprop_get(self, vertex_id: int, name: str) -> Optional[str]:
        c = self.conn.cursor()
        c.execute(
            "SELECT value FROM vertex_props WHERE vertex_id=? AND name=?",
            (vertex_id, name),
        )
        row = c.fetchone()
        return row[0] if row else None

    def _vflt_get(self, vertex_id: int, name: str) -> Optional[float]:
        c = self.conn.cursor()
        c.execute(
            "SELECT value FROM vertex_float_props WHERE vertex_id=? AND name=?",
            (vertex_id, name),
        )
        row = c.fetchone()
        return row[0] if row else None

    def _vint_get(self, vertex_id: int, name: str) -> Optional[int]:
        c = self.conn.cursor()
        c.execute(
            "SELECT value FROM vertex_int_props WHERE vertex_id=? AND name=?",
            (vertex_id, name),
        )
        row = c.fetchone()
        return row[0] if row else None

    def _row_to_atomic(self, d: dict) -> LanguageAtomic:
        """Reconstruct a LanguageAtomic from a query result row.

        Uses node_guid (the arc-node vertex's own guid = LanguageAtomic.guid)
        rather than the arc guid, preserving correct version identity when an
        arc is reused across multiple versions of the same triple.
        """
        node_id = d["anchor"]
        c = self.conn.cursor()
        c.execute("SELECT name FROM vertices WHERE id=?", (d["start"],))
        subj = c.fetchone()[0]
        c.execute("SELECT name FROM vertices WHERE id=?", (d["end"],))
        obj = c.fetchone()[0]

        return LanguageAtomic(
            subject     = subj,
            atomic_type = AtomicType(d["type"]),
            object_     = obj,
            guid        = d["node_guid"],   # arc-node vertex guid = version id
            confidence  = self._vflt_get(node_id, "soka.confidence") or 1.0,
            valid_from  = self._vprop_get(node_id, "soka.valid_from")  or "",
            valid_until = self._vprop_get(node_id, "soka.valid_until"),
            version     = self._vint_get(node_id, "soka.version")     or 1,
            supersedes  = self._vprop_get(node_id, "soka.supersedes"),
            context     = self._vprop_get(node_id, "soka.context"),
        )

    # ── Representation ────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        c = self.conn.cursor()
        c.execute("SELECT count(id) FROM arcs WHERE graph_id=?",
                  (self._graph_id,))
        n_arcs = c.fetchone()[0]
        c.execute(
            "SELECT count(id) FROM vertices WHERE graph_id=? AND type=?",
            (self._graph_id, CONCEPT),
        )
        n_concepts = c.fetchone()[0]
        return (
            f"Metagraph(graph={self.graph_name!r}, "
            f"concepts={n_concepts}, atomics={n_arcs})"
        )
