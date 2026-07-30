#!/usr/bin/env python3
# soka/knowledge/Concept.py
# Concept — an entity (vertex) in an in-memory metagraph, carrying its own
# adjacency (arcs) and the depth-/breadth-first traversal operators.
#
# Ported from the prototype's cor/metagraph/MetaGraph.py (Vertex + Arc) and
# cor/knowledge/Concept.py, adapted to SOKA and cleaned.  Fixes carried over
# from the prototype (see PLAN.A.md §5):
#   * to_id: byteorder pinned 'big' (prototype omitted it → TypeError on <3.11)
#   * clone: prototype passed 5 args to a 4-arg ctor and read attributes a DB
#            vertex does not have; here clone copies a Concept cleanly
#   * bfs:   prototype bfs() called traverse_bfs with missing args AND its
#            recursion loop was dead (every child already in `visited`), so it
#            never traversed past depth 1.  Re-implemented correctly below.

from __future__ import annotations

import hashlib
import uuid
from typing import Optional

from utilities.Errors import ErrorCode

_OK = (ErrorCode.NOERROR, ErrorCode.ERROR_CONTINUE)


class Arc:
    """A directed arc between two Concepts, optionally qualified by an anchor.

    Attributes
    ----------
    start, end : the endpoint Concepts.
    type       : the arc primitive (AtomicType×10 → 10..70), or 0 if untyped.
    anchor     : the qualifier Concept φ(e) (verb for a Relation, heuristic for
                 an Operation), or None.
    weight, name, guid, id : provenance / bookkeeping carried from the store.
    """

    def __init__(self, start, end, id=-1, weight=1.0, name="",
                 anchor=None, type=0, guid=None):
        self.start = start
        self.end = end
        self.id = id
        self.weight = weight
        self.name = name
        self.anchor = anchor
        self.type = type
        self.guid = guid if guid is not None else uuid.uuid4()

    def __repr__(self) -> str:
        s = getattr(self.start, "name", self.start)
        e = getattr(self.end, "name", self.end)
        return f"Arc({s!r} -[{self.type}]-> {e!r})"


class Concept:
    """A named knowledge entity — a vertex with adjacency and traversal.

    The id defaults to a stable hash of the name (``to_id``) so that the same
    concept name yields the same id across different databases; this is what
    lets set operations merge concepts by name across corpora.
    """

    def __init__(self, name: str = "", id: int = -1, weight: float = 1.0,
                 kind: int = 0, guid=None):
        if id == -1 and name != "":
            id = Concept.to_id(name)
        self.id = id
        self.name = name
        self.weight = weight
        self.kind = kind                       # VertexKind (10..80) or 0
        self.guid = guid if guid is not None else uuid.uuid4()
        self.arcs: list[Arc] = []
        self.anchor: Optional["Concept"] = None

    # ── identity ────────────────────────────────────────────────────────────
    @staticmethod
    def to_id(name: str) -> int:
        """Stable 32-bit id derived from the name (sha256, high 4 bytes)."""
        return int.from_bytes(
            hashlib.sha256(name.encode("utf-8")).digest()[:4], "big"
        )

    @staticmethod
    def clone(v: "Concept") -> "Concept":
        """Copy a Concept's scalar fields (not its arcs)."""
        return Concept(v.name, v.id, v.weight, getattr(v, "kind", 0), v.guid)

    # ── adjacency ───────────────────────────────────────────────────────────
    def connected(self, b) -> bool:
        return any(a.end == b for a in self.arcs)

    def detach(self, b) -> bool:
        for a in self.arcs:
            if a.end == b:
                self.arcs.remove(a)
                return True
        return False

    @property
    def num_arcs(self) -> int:
        return len(self.arcs)

    # ── traversal ─────────────────────────────────────────────────────────────
    def for_each_vertex(self, fn, ctxt):
        """Invoke ``fn(neighbour, ctxt)`` for each directly-connected vertex."""
        result = ErrorCode.NOERROR
        for a in self.arcs:
            result = fn(a.end, ctxt)
            if result in _OK:
                continue
            return result
        return result

    def dfs(self, fn, ctxt, visitanchor=False, depth=1024, preproc=None, postproc=None):
        """Depth-first traversal (ported faithfully from the prototype).

        ``fn(node, ctxt, level)`` is called per node; ``preproc``/``postproc``
        bracket the descent into each child; all callbacks return an ErrorCode.
        """
        if depth <= 0:
            return ErrorCode.NOERROR
        visited = {self}
        result = self._visit(fn, ctxt, visitanchor, visited, depth, preproc, postproc, True)
        if result in _OK:
            return self._traverse_dfs(fn, ctxt, depth - 1, visitanchor, visited, preproc, postproc)
        return result

    def bfs(self, fn, ctxt, visitanchor=False, depth=1024, preproc=None, postproc=None):
        """Breadth-first (level-order) traversal.

        A correct re-implementation: the prototype's bfs was non-functional
        (wrong call arity and a dead recursion loop).  Same callback contract
        as ``dfs``.
        """
        if depth <= 0:
            return ErrorCode.NOERROR
        visited = {self}
        result = fn(self, ctxt, depth)
        if result not in _OK:
            return ErrorCode.ERROR_CONTINUE if result == ErrorCode.ERROR_NO_MORE_ITEMS else result

        frontier = [self]
        level = depth
        while frontier and level > 0:
            nxt: list[Concept] = []
            for node in frontier:
                for a in node.arcs:
                    child = a.end
                    if child in visited:
                        continue
                    visited.add(child)
                    r = self._call_bracketed(fn, ctxt, child, level, preproc, postproc)
                    if r is not None:
                        return r
                    nxt.append(child)
                    if visitanchor and child.anchor is not None and child.anchor not in visited:
                        visited.add(child.anchor)
                        r = self._call_bracketed(fn, ctxt, child.anchor, level, preproc, postproc)
                        if r is not None:
                            return r
                        nxt.append(child.anchor)
            frontier = nxt
            level -= 1
        return ErrorCode.NOERROR

    # ── traversal internals ───────────────────────────────────────────────────
    @staticmethod
    def _call_bracketed(fn, ctxt, node, level, preproc, postproc):
        """Run preproc → fn → postproc on one node; return an ErrorCode to abort
        the traversal, or None to continue."""
        if preproc is not None:
            r = preproc(node, ctxt, level)
            if r == ErrorCode.ERROR_NO_MORE_ITEMS:
                return ErrorCode.ERROR_CONTINUE
            if r not in _OK:
                return r
        r = fn(node, ctxt, level)
        if r == ErrorCode.ERROR_NO_MORE_ITEMS:
            return ErrorCode.ERROR_CONTINUE
        if r not in _OK:
            return r
        if postproc is not None:
            r = postproc(node, ctxt, level)
            if r == ErrorCode.ERROR_NO_MORE_ITEMS:
                return ErrorCode.ERROR_CONTINUE
            if r not in _OK:
                return r
        return None

    def _traverse_dfs(self, fn, ctxt, maxlevel, visitanchor, visited, preproc, postproc):
        result = ErrorCode.NOERROR
        if maxlevel <= 0:
            return result
        for a in self.arcs:
            if a.end in visited:
                continue
            visited.add(a.end)
            if preproc is not None:
                result = preproc(a.end, ctxt, maxlevel)
                if result == ErrorCode.ERROR_NO_MORE_ITEMS:
                    return ErrorCode.ERROR_CONTINUE
                if result not in _OK:
                    return result
            result = a.end._visit(fn, ctxt, visitanchor, visited, maxlevel, preproc, postproc, True)
            if result == ErrorCode.ERROR_NO_MORE_ITEMS:
                return ErrorCode.ERROR_CONTINUE
            if result not in _OK:
                return result
            result = a.end._traverse_dfs(fn, ctxt, maxlevel - 1, visitanchor, visited, preproc, postproc)
            if result not in _OK:
                return result
            if postproc is not None:
                result = postproc(a.end, ctxt, maxlevel)
                if result == ErrorCode.ERROR_NO_MORE_ITEMS:
                    return ErrorCode.ERROR_CONTINUE
                if result not in _OK:
                    return result
        return result

    def _visit(self, fn, ctxt, visitanchor, visited, maxlevel, preproc, postproc, isdfs=True):
        visited.add(self)
        result = fn(self, ctxt, maxlevel)
        if result == ErrorCode.ERROR_NO_MORE_ITEMS:
            return ErrorCode.ERROR_CONTINUE
        if visitanchor is False or self.anchor is None:
            return result
        if result not in _OK:
            return result

        visited.add(self.anchor)
        if preproc is not None:
            result = preproc(self.anchor, ctxt, maxlevel)
            if result == ErrorCode.ERROR_NO_MORE_ITEMS:
                return ErrorCode.ERROR_CONTINUE
            if result not in _OK:
                return result
        result = fn(self.anchor, ctxt, maxlevel)
        if result not in (*_OK, ErrorCode.ERROR_NO_MORE_ITEMS):
            return result
        if postproc is not None:
            result = postproc(self.anchor, ctxt, maxlevel)
            if result == ErrorCode.ERROR_NO_MORE_ITEMS:
                return ErrorCode.ERROR_CONTINUE
            if result not in _OK:
                return result
        return self.anchor._traverse_dfs(fn, ctxt, maxlevel, visitanchor, visited, preproc, postproc)

    # ── representation ────────────────────────────────────────────────────────
    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"Concept({self.name!r}, id={self.id}, kind={self.kind})"
