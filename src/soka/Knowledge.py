#!/usr/bin/env python3
# soka/knowledge/Knowledge.py
# Knowledge — a repository manager over one or more metagraph .s3db files.
#
# Ported from cor/knowledge/Knowledge.py, adapted to SOKA.  The prototype's
# DB→Conception loader was unusable (Concept.clone crashed, see PLAN.A.md §5),
# so the sample hand-rolled its own loader; this is that working loader, made a
# first-class method and read **file-global** so it handles both single-graph
# SOKA databases and the extractor's per-sentence-graph / NULL-graph_id
# literary databases alike.

from __future__ import annotations

import os
import shutil
import sqlite3
from pathlib import Path
from typing import Optional

from soka.Concept import Concept
from soka.Conception import Conception
from soka.types import normalize_vertex_kind
from utilities.Errors import ErrorCode


def _db_path(name: str) -> str:
    return name if name.lower().endswith(".s3db") else f"{name}.s3db"


def _as_int(x) -> Optional[int]:
    """Coerce a DB cell to int, tolerating None / '' / non-numeric."""
    if x is None or x == "":
        return None
    try:
        return int(x)
    except (ValueError, TypeError):
        return None


class Knowledge:
    """Owns a metagraph database file and hands out Conceptions / a Language.

    Parameters
    ----------
    name       : path to the ``.s3db`` (the ``.s3db`` suffix is optional).
    template   : template DB to copy when *name* does not yet exist; defaults to
                 ``data/graph.s3db`` shipped with SOKA.
    graph_name : logical graph name used when writing (via ``speak()``).
    """

    def __init__(self, name: str, template: Optional[str] = None,
                 graph_name: str = "soka"):
        self.path = _db_path(name)
        self.graph_name = graph_name
        if not os.path.exists(self.path):
            tpl = template or self.default_template()
            if tpl is None or not os.path.exists(tpl):
                raise FileNotFoundError(
                    f"Database {self.path!r} does not exist and no template was found."
                )
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
            shutil.copy(tpl, self.path)

        self.conn = sqlite3.connect(self.path)
        self._language = None      # lazy Language (write path — P4)
        self._mg = None            # lazy Metagraph (write path — P4)

    # ── lifecycle ─────────────────────────────────────────────────────────────
    @staticmethod
    def default_template() -> Optional[str]:
        env = os.environ.get("SOKA_TEMPLATE")
        if env and os.path.isfile(env):
            return env
        tpl = Path(__file__).resolve().parents[3] / "data" / "graph.s3db"
        return str(tpl) if tpl.is_file() else None

    @property
    def graph(self):
        return self.metagraph().graph
    
    def metagraph(self):
        """Return a Metagraph bound to this database for writes (lazy)."""
        if self._mg is None:
            from soka.Metagraph import Metagraph   # local import (avoids cycle)
            self._mg = Metagraph(self.path, self.graph_name)
        return self._mg

    def close(self) -> None:
        if self._mg is not None:
            self._mg.close()
        self.conn.close()

    def __enter__(self) -> "Knowledge":
        return self

    def __exit__(self, *_) -> None:
        self.close()

    # ── reads → Conception ────────────────────────────────────────────────────
    def get_all(self) -> Conception:
        """Load the entire database into an in-memory Conception (file-global).

        Vertices are keyed by name with a stable ``Concept.to_id`` so that set
        operations merge concepts across databases; vertex kinds are normalised
        to the canonical 10..80 encoding.
        """
        conception = Conception()
        cur = self.conn.cursor()

        dbid_to_name: dict[int, str] = {}
        cur.execute("SELECT id, name, value, type, guid FROM vertices")
        for vid, name, value, vtype, guid in cur.fetchall():
            vid = _as_int(vid)
            if name is None or vid is None:
                continue
            dbid_to_name[vid] = name
            conception.add(Concept(
                name,
                weight=float(value) if value is not None else 1.0,
                kind=normalize_vertex_kind(vtype),
                guid=guid,
            ))

        cur.execute(
            "SELECT id, name, weight, type, start, end, anchor, guid FROM arcs"
        )
        for aid, aname, weight, atype, start, end, anchor, guid in cur.fetchall():
            si, ei = _as_int(start), _as_int(end)
            s = dbid_to_name.get(si) if si is not None else None
            e = dbid_to_name.get(ei) if ei is not None else None
            if not s or not e:
                continue
            ai = _as_int(anchor)
            anchor_name = dbid_to_name.get(ai) if ai else None
            conception.join(
                s, e,
                weight=float(weight) if weight is not None else 1.0,
                name=aname or "",
                anchor=anchor_name,
                type=_as_int(atype) or 0,
                guid=guid,
                aid=_as_int(aid) if _as_int(aid) is not None else -1,
            )
        return conception

    def slice(self, name: str, depth: int = 3) -> Conception:
        """Return the sub-conception within *depth* hops of concept *name*."""
        full = self.get_all()
        root = full.get_vertex(name)
        if root is None:
            raise ValueError(f"Concept {name!r} not found in {self.path!r}.")

        keep: set[int] = set()

        def _mark(node, ctxt, level):
            keep.add(node.id)
            return ErrorCode.NOERROR

        root.bfs(_mark, None, depth=depth + 1)
        full.filter(keep)
        full.root = full.get_vertex(name)
        return full

    def __getitem__(self, name: str) -> Optional[Concept]:
        """Return a Concept for *name* (file-global), or None if absent."""
        cur = self.conn.cursor()
        cur.execute(
            "SELECT name, value, type, guid FROM vertices WHERE name=? LIMIT 1",
            (name,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        nm, value, vtype, guid = row
        return Concept(
            nm,
            weight=float(value) if value is not None else 1.0,
            kind=normalize_vertex_kind(vtype),
            guid=guid,
        )

    # ── writes → Language (implemented in P4) ─────────────────────────────────
    def speak(self):
        """Return a Language bound to this database (lazy)."""
        if self._language is None:
            from soka.Language import Language   # local import (P4)
            self._language = Language(self)
        return self._language

    def __repr__(self) -> str:
        return f"Knowledge(path={self.path!r})"
