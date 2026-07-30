"""P0 — dfs / bfs over the in-memory metagraph.

The bfs case reaches a depth-2 node (``D``), which the prototype's bfs could
never do (its recursion loop was dead) — so this locks the fix in.
"""

from __future__ import annotations

from utilities.Errors import ErrorCode
from soka.Conception import Conception


class Collector:
    def __init__(self):
        self.names: list[str] = []


def _collect(node, ctxt, level):
    ctxt.names.append(node.name)
    return ErrorCode.NOERROR


def graph() -> Conception:
    # A → {B, C}; B → D; C → D  (D is two hops from A)
    return Conception().load({"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []})


def test_dfs_visits_every_node_once_from_root():
    ctxt = Collector()
    graph().root.dfs(_collect, ctxt)
    assert ctxt.names[0] == "A"
    assert set(ctxt.names) == {"A", "B", "C", "D"}
    assert len(ctxt.names) == 4            # D visited once despite two parents


def test_bfs_is_level_order_and_reaches_depth_two():
    ctxt = Collector()
    graph().root.bfs(_collect, ctxt)
    assert ctxt.names[0] == "A"
    assert set(ctxt.names) == {"A", "B", "C", "D"}
    # breadth-first: the depth-2 node comes after both depth-1 nodes
    assert ctxt.names.index("D") > ctxt.names.index("B")
    assert ctxt.names.index("D") > ctxt.names.index("C")


def test_dfs_depth_limit_prunes():
    ctxt = Collector()
    graph().root.dfs(_collect, ctxt, depth=1)   # root only
    assert ctxt.names == ["A"]
