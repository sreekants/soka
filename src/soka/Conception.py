#!/usr/bin/env python3
# soka/knowledge/Conception.py
# Conception — a subgraph of related concepts extracted from a metagraph, with
# set semantics (union / intersection / difference / symmetric-difference).
#
# The in-memory graph substrate is *folded into* Conception (no separate base
# class), so a Conception owns its {name: Concept} vertex map directly and the
# traversal lives on Concept.  Ported from cor/knowledge/Conception.py +
# cor/metagraph/MetaGraph.py, cleaned (see PLAN.A.md §5):
#   * remove(): the prototype left the removed vertex's outbound arcs dangling
#               and could KeyError; here every arc touching the vertex is
#               detached and the root is reassigned.
#   * clone():  the prototype re-joined the root's arcs after copy_to already
#               copied them (duplicate arcs); here clone is a plain copy_to.

from __future__ import annotations

from typing import Optional

from utilities.Errors import ErrorCode
from soka.Concept import Arc, Concept


class Conception:
    """An in-memory metagraph slice with set-algebra over its concepts."""

    def __init__(self, name: Optional[str] = None, kb=None, depth: int = 3):
        self.vertices: dict[str, Concept] = {}
        self.root: Optional[Concept] = None
        if name is not None and kb is not None:
            kb.load(self, name, depth)

    # ── construction ──────────────────────────────────────────────────────────
    def new_vertex(self, id: int = -1, weight: float = 1.0, name: str = "",
                   kind: int = 0, guid=None) -> Concept:
        return Concept(name, id, weight, kind, guid)

    def add(self, vertex: Concept) -> bool:
        """Add a vertex; return False if one with the same name already exists."""
        if self.vertices.get(vertex.name) is not None:
            return False
        self.vertices[vertex.name] = vertex
        if self.root is None:
            self.root = vertex
        return True

    def remove(self, vertex: Concept) -> None:
        """Remove a vertex and detach every arc that touches it."""
        vid = vertex.id
        for v in self.vertices.values():
            if v.arcs:
                v.arcs = [a for a in v.arcs
                          if a.start.id != vid and a.end.id != vid]
        self.vertices.pop(vertex.name, None)
        if self.root is not None and self.root.id == vid:
            self.root = next(iter(self.vertices.values()), None)

    def filter(self, matches: set) -> "Conception":
        """Keep only the vertices whose id is in *matches*."""
        for v in [v for v in self.vertices.values() if v.id not in matches]:
            self.remove(v)
        return self

    def join(self, a, b, weight: float = 1.0, name: str = "", anchor=None,
             type: int = 0, guid=None, aid: int = -1) -> Optional[Arc]:
        """Add an arc a→b (a, b given by name / id / Concept).  Returns the Arc
        or None if either endpoint is unknown."""
        va = self.get_vertex(a)
        vb = self.get_vertex(b)
        if va is None or vb is None:
            return None
        arc = Arc(va, vb, aid, weight, name, self._resolve_anchor(anchor), type, guid)
        va.arcs.append(arc)
        return arc

    def _resolve_anchor(self, anchor) -> Optional[Concept]:
        if anchor is None:
            return None
        if isinstance(anchor, Concept):
            return anchor
        return self.get_vertex(anchor)

    def detach(self, a, b) -> bool:
        v = self.get_vertex(a)
        return v.detach(self.get_vertex(b)) if v is not None else False

    def connected(self, a, b) -> bool:
        v = self.get_vertex(a)
        return v.connected(self.get_vertex(b)) if v is not None else False

    # ── lookup ────────────────────────────────────────────────────────────────
    def get_vertex(self, id) -> Optional[Concept]:
        if isinstance(id, Concept):
            return self.vertices.get(id.name)
        if isinstance(id, int):
            for v in self.vertices.values():
                if v.id == id:
                    return v
            return None
        return self.vertices.get(id, None)

    def get_arc(self, start, end) -> Optional[Arc]:
        v = self.get_vertex(start)
        e = self.get_vertex(end)
        if v is None or e is None:
            return None
        for a in v.arcs:
            if a.end.id == e.id:
                return a
        return None

    def to_set(self) -> set:
        return {v.id for v in self.vertices.values()}

    @property
    def num_vertices(self) -> int:
        return len(self.vertices)

    @property
    def num_arcs(self) -> int:
        return sum(v.num_arcs for v in self.vertices.values())

    # ── iteration ─────────────────────────────────────────────────────────────
    def for_each_vertex(self, fn, ctxt):
        result = ErrorCode.NOERROR
        for v in self.vertices.values():
            result = fn(v, ctxt)
            if result in (ErrorCode.NOERROR, ErrorCode.ERROR_CONTINUE):
                continue
            break
        return result

    def for_each_arcs(self, fn, ctxt):
        result = ErrorCode.NOERROR
        for v in self.vertices.values():
            for a in v.arcs:
                result = fn(a, ctxt)
                if result in (ErrorCode.NOERROR, ErrorCode.ERROR_CONTINUE):
                    continue
                return result
        return result

    # ── copy / clone ──────────────────────────────────────────────────────────
    def copy_to(self, copy: "Conception") -> "Conception":
        for v in self.vertices.values():
            copy.add(copy.new_vertex(v.id, v.weight, v.name, v.kind, v.guid))
        for v in self.vertices.values():
            for a in v.arcs:
                anchor_name = a.anchor.name if a.anchor is not None else None
                copy.join(a.start.name, a.end.name, a.weight, a.name,
                          anchor_name, a.type, a.guid, a.id)
        return copy

    def clone(self) -> "Conception":
        copy = Conception()
        self.copy_to(copy)
        if self.root is not None:
            copy.root = copy.get_vertex(self.root.name)
        return copy

    # ── set algebra ───────────────────────────────────────────────────────────
    def union(self, rhs: "Conception") -> "Conception":
        return self.clone().union_update(rhs)

    def intersection(self, rhs: "Conception") -> "Conception":
        return self.clone().intersection_update(rhs)

    def difference(self, rhs: "Conception") -> "Conception":
        return self.clone().difference_update(rhs)

    def symmetric_difference(self, rhs: "Conception") -> "Conception":
        return self.clone().symmetric_difference_update(rhs)

    def union_update(self, rhs: "Conception") -> "Conception":
        rhs.copy_to(self)
        return self

    def intersection_update(self, rhs: "Conception") -> "Conception":
        return self.filter(self.to_set() & rhs.to_set())

    def difference_update(self, rhs: "Conception") -> "Conception":
        return self.filter(self.to_set() - rhs.to_set())

    def symmetric_difference_update(self, rhs: "Conception") -> "Conception":
        result = self.to_set() ^ rhs.to_set()
        rhs.copy_to(self)          # incorporate rhs's vertices/arcs, then filter
        return self.filter(result)

    __add__ = union
    __sub__ = difference
    __truediv__ = intersection
    __mod__ = symmetric_difference

    # ── dict-literal construction (used by tests / fixtures) ──────────────────
    def load(self, info: dict) -> "Conception":
        """Build a graph from ``{name: [neighbour, …]}``."""
        for k in info:
            self.add(Concept(k))
        for k, neighbours in info.items():
            for e in neighbours:
                if self.get_vertex(e) is None:
                    self.add(Concept(e))
                self.join(k, e)
        return self

    # ── projection ────────────────────────────────────────────────────────────
    @property
    def name(self) -> Optional[str]:
        return None if self.root is None else self.root.name

    @property
    def weight(self) -> Optional[float]:
        return None if self.root is None else self.root.weight

    def __str__(self) -> str:
        if self.root is None:
            return "<empty conception>"
        ctxt = _PrintCtxt()
        self.root.dfs(_print_node, ctxt, True, 1024, _print_pre, _print_post)
        return "\n".join(ctxt.lines)

    def __repr__(self) -> str:
        return (f"Conception(root={self.name!r}, "
                f"vertices={self.num_vertices}, arcs={self.num_arcs})")


# ── pretty-print helpers (dfs callbacks) ──────────────────────────────────────
class _PrintCtxt:
    def __init__(self):
        self.lines: list[str] = []
        self.indent = 0


def _print_pre(node, ctxt, level):
    ctxt.indent += 1
    return ErrorCode.ERROR_CONTINUE


def _print_post(node, ctxt, level):
    ctxt.indent -= 1
    return ErrorCode.ERROR_CONTINUE


def _print_node(node, ctxt, level):
    ctxt.lines.append(f"{' ' * ctxt.indent}{ctxt.indent}-Node: {node.name} (id={node.id})")
    return ErrorCode.ERROR_CONTINUE
