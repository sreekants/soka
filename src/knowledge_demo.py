#!/usr/bin/env python3
# soka/knowledge_demo.py
# Knowledge-layer demonstration — the deliberative concept calculus (§6.5–6.7).
#
# Two modes:
#   * Corpus  — if the Frankenstein / Dracula metagraphs are available, load
#               both, merge them by shared vertex name (the paper's "combined
#               graph"), run the 21-rule calculus and reproduce the §6.7 firings,
#               including the cross-text *emergence* effect.
#   * Authored — otherwise, speak a tiny world with Language and run the calculus
#               on it, so the demo always produces output.
#
# Set SOKA_EXAMPLE_DIR to the folder holding frankenstein_output/ and
# dracula_output/ (defaults to the author's local path).

import os
import shutil
import sys
import tempfile
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from soka.Knowledge import Knowledge
from soka.Calculus import Calculus

DIVIDER = "─" * 72
_DEFAULT_EXAMPLES = r"C:\Users\sreekans\OneDrive - NTNU\Documents\Claude\Projects\Lingua Primae - Frankenstein"


def section(title: str) -> None:
    print(f"\n{DIVIDER}\n  {title}\n{DIVIDER}")


def top(firings, rule_prefix, n=5):
    fs = sorted((f for f in firings if f.rule.startswith(rule_prefix)),
                key=lambda f: -f.support)
    return fs[:n]


def corpus_demo(frank_db: Path, drac_db: Path) -> None:
    print("\n" + "═" * 72)
    print("  SOKA KNOWLEDGE LAYER — the Concept Calculus over two novels")
    print("═" * 72)

    frank = Knowledge(str(frank_db)).get_all()
    drac = Knowledge(str(drac_db)).get_all()
    combined = frank.union(drac)

    section("Corpora (base facts) — paper Table 2")
    print(f"  Frankenstein : {frank.num_vertices:>5} concepts, {frank.num_arcs:>5} facts")
    print(f"  Dracula      : {drac.num_vertices:>5} concepts, {drac.num_arcs:>5} facts")
    print(f"  Combined     : {combined.num_vertices:>5} concepts, {combined.num_arcs:>5} facts"
          f"   (merged by shared name)")

    drac_fit = Calculus(drac).fit(theta=3)
    section("Rule 17 · Relation Schema — verbs promoted to relation types (Dracula)")
    for f in top(drac_fit, "R17"):
        print(f"    isa({f.a}, Relation)   ·  {f.support} pairs")

    section("Rule 11 · Property Association — co-occurring properties (Dracula)")
    for f in top(drac_fit, "R11", 3):
        print(f"    rel({f.a}, {f.b})   ·  {f.support} entities")

    section("Rule 12 · Shared-Property Similarity — parallel characters (Dracula)")
    for f in top(drac_fit, "R12", 4):
        print(f"    rel({f.a}, {f.b})   ·  {f.support} shared  via {{{', '.join(f.witnesses[:5])}}}")

    frank_fit = Calculus(frank).fit(theta=3)
    section("Rule 21 · Identity from Similarity — an alias the extractor split (Frankenstein)")
    for f in top(frank_fit, "R21", 5):
        print(f"    den({f.a}, {f.b})   ·  {f.support} witnesses  via {{{', '.join(f.witnesses[:3])}}}")

    section("Emergence — composition across sources (§6.7)")
    n_comb = len(Calculus(combined).fit(theta=3))
    n_sum = len(frank_fit) + len(drac_fit)
    delta = n_comb - n_sum
    print(f"  Read separately : {len(frank_fit)} + {len(drac_fit)} = {n_sum} firings")
    print(f"  Combined graph  : {n_comb} firings")
    print(f"  Emergent (join across texts) : +{delta}  (+{100*delta//n_sum}%)")
    print("\n  These extra meta-concepts exist only because a Frankenstein fact")
    print("  can now join a Dracula fact through a shared vertex — knowledge stated")
    print("  in neither text, discovered by the calculus.\n")


def authored_demo() -> None:
    print("\n" + "═" * 72)
    print("  SOKA KNOWLEDGE LAYER — the Concept Calculus (authored world)")
    print("  [example corpora not found; speaking a small world instead]")
    print("═" * 72)

    tmp = Path(tempfile.mkdtemp(prefix="soka_knowledge_"))
    template = Path(_HERE).parent / "data" / "graph.s3db"
    db = tmp / "world.s3db"
    shutil.copy(template, db)

    kb = Knowledge(str(db), graph_name="world")
    say = kb.speak()
    for who in ("Socrates", "Plato", "Aristotle"):
        say.IS_A(who, "man")
        say.HAS(who, "wise")
        say.HAS(who, "greek")
    say.RELATES("Plato", "Socrates", by="taught")
    say.IS_A("man", "mortal")

    section("Spoken facts → calculus")
    firings = Calculus(kb.get_all()).fit(theta=2)
    for rule in ("R11", "R12", "R13", "R7"):
        for f in top(firings, rule, 3):
            via = f"  via {{{', '.join(map(str, f.witnesses[:3]))}}}" if f.witnesses else ""
            print(f"    [{f.rule.split(None, 1)[1]}]  {f.a} ~ {f.b}  (support {f.support}){via}")
    kb.close()
    print()


def main() -> None:
    example_dir = Path(os.environ.get("SOKA_EXAMPLE_DIR", _DEFAULT_EXAMPLES))
    frank = example_dir / "frankenstein_output" / "graph.s3db"
    drac = example_dir / "dracula_output" / "graph.s3db"
    if frank.exists() and drac.exists():
        corpus_demo(frank, drac)
    else:
        authored_demo()


if __name__ == "__main__":
    main()
