#!/usr/bin/env python3
# soka/demo.py
# SOKA Demonstration — the Pluto reclassification scenario.
#
# This script exercises all seven layers of the SOKA prototype:
#
#   1.  lingua_prima   — LanguageAtomic and AtomicType
#   2.  metagraph      — Metagraph (SQLite persistence)
#   3.  reactive       — ReactiveProcess κ  (ingest + conflict detection)
#   4.  deliberative   — DeliberativeProcess Δ (conflict resolution)
#   5.  query          — QueryEngine (temporal queries)
#
# Scenario
# --------
# 1930  Clyde Tombaugh discovers Pluto; it is classified as the 9th Planet.
# 2005  Eris is discovered — similar size to Pluto, beyond Neptune.
#       This creates a classification conflict: is Pluto a Planet or
#       a Dwarf Planet (the newly proposed IAU category)?
# 2006  The IAU vote reclassifies Pluto as a Dwarf Planet.
#       SOKA supersedes the old "Planet" atomic and asserts the new one.
#
# After running the script you should see:
#   • The conflict detected in 2005 (two simultaneous active classifications).
#   • The deliberative resolution in 2006 (recency_win → Dwarf Planet wins).
#   • A temporal query showing what was believed in 1970 (Planet).
#   • A temporal query showing what is believed today (Dwarf Planet).
#   • The full provenance chain ordered oldest → newest.

import os
import sys
import tempfile
import shutil

# ── Bootstrap import path ─────────────────────────────────────────────────────
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from soka.LinguaPrimae import AtomicType, LanguageAtomic
from soka.Metagraph import Metagraph
from soka.Reactive import ReactiveProcess
from soka.Deliberative import DeliberativeProcess
from soka.Query import QueryEngine


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

DIVIDER = "─" * 72

def section(title: str) -> None:
    print(f"\n{DIVIDER}")
    print(f"  {title}")
    print(DIVIDER)

def bullet(label: str, value) -> None:
    print(f"  {label:<28} {value}")


# ─────────────────────────────────────────────────────────────────────────────
# Demo
# ─────────────────────────────────────────────────────────────────────────────

def run_demo(db_path: str) -> None:
    print("\n" + "═" * 72)
    print("  SOKA PROTOTYPE DEMONSTRATION")
    print("  Scenario: The Reclassification of Pluto (1930 → 2006 → present)")
    print("═" * 72)

    with Metagraph(db_path, graph_name="pluto_demo") as mg:
        kappa = ReactiveProcess(mg, min_confidence=0.0)
        delta = DeliberativeProcess(mg, confidence_threshold=0.05,
                                    prefer_recency=True)
        qe    = QueryEngine(mg)

        # ── Phase 1: 1930 — Discovery ─────────────────────────────────────────
        section("Phase 1 · 1930 — Pluto discovered and classified as a Planet")

        a_planet = LanguageAtomic(
            subject     = "Pluto",
            atomic_type = AtomicType.CLASSIFICATION,
            object_     = "Planet",
            confidence  = 1.0,
            valid_from  = "1930-02-18T00:00:00+00:00",
        )
        r1 = kappa.ingest(a_planet)
        bullet("Ingest result:",  r1)
        bullet("Conflicts detected:", len(r1.conflicts))

        # Also add some attributions for richness
        kappa.ingest(LanguageAtomic(
            "Pluto", AtomicType.ATTRIBUTION, "diameter_km=2376",
            confidence=0.95, valid_from="1930-02-18T00:00:00+00:00"
        ))
        kappa.ingest(LanguageAtomic(
            "Pluto", AtomicType.RELATION, "Sun",
            confidence=1.0, valid_from="1930-02-18T00:00:00+00:00",
        ))
        kappa.ingest(LanguageAtomic(
            "Pluto", AtomicType.COLLECTION, "Solar System",
            confidence=1.0, valid_from="1930-02-18T00:00:00+00:00",
        ))

        print("\n  Snapshot after 1930 discovery:")
        for pred, obj in qe.snapshot("Pluto").items():
            print(f"    {pred:<18} → {obj}")

        # ── Phase 2: 2005 — Eris and the conflict ─────────────────────────────
        section("Phase 2 · 2005 — Eris discovered; 'Dwarf Planet' category proposed")

        a_dwarf = LanguageAtomic(
            subject     = "Pluto",
            atomic_type = AtomicType.CLASSIFICATION,
            object_     = "DwarfPlanet",
            confidence  = 0.70,          # IAU debate still ongoing
            valid_from  = "2005-07-29T00:00:00+00:00",
        )
        r2 = kappa.ingest(a_dwarf)
        bullet("Ingest result:",  r2)
        bullet("Conflicts detected:", len(r2.conflicts))

        if r2.conflicts:
            for cf in r2.conflicts:
                print(f"\n  ⚠  {cf}")

        # ── Phase 3: 2006 — Deliberative resolution ───────────────────────────
        section("Phase 3 · 2006 — IAU vote; deliberative process resolves conflict")

        # Before resolving, update the DwarfPlanet atomic's confidence to 1.0
        # (the IAU vote is now definitive).  We do this by superseding it.
        a_dwarf_final = LanguageAtomic(
            subject     = "Pluto",
            atomic_type = AtomicType.CLASSIFICATION,
            object_     = "DwarfPlanet",
            confidence  = 1.0,
            valid_from  = "2006-08-24T00:00:00+00:00",
            version     = 2,
        )
        node_id_final = mg.supersede(a_dwarf.guid, a_dwarf_final)
        bullet("DwarfPlanet atomic updated (node_id):", node_id_final)

        # Now run the deliberative cycle
        reports = delta.run_full_cycle()
        bullet("Conflicts resolved:", len(reports))

        for rpt in reports:
            print(f"\n  Resolution:")
            print(f"    Strategy : {rpt.strategy.name}")
            print(f"    Winner   : {rpt.winner.object_ if rpt.winner else '—'}")
            print(f"    Notes    : {rpt.notes}")

        # ── Phase 4: Temporal queries ─────────────────────────────────────────
        section("Phase 4 · Temporal queries")

        q1970 = qe.at("Pluto", "1970-01-01T00:00:00+00:00", AtomicType.CLASSIFICATION)
        print(f"\n  What was Pluto classified as in 1970?")
        for a in q1970:
            print(f"    → {a.object_!r}  (conf={a.confidence:.2f})")

        q2004 = qe.at("Pluto", "2004-01-01T00:00:00+00:00", AtomicType.CLASSIFICATION)
        print(f"\n  What was Pluto classified as in 2004 (before Eris / IAU debate)?")
        for a in q2004:
            print(f"    → {a.object_!r}  (conf={a.confidence:.2f})")

        q_now = qe.present("Pluto", AtomicType.CLASSIFICATION)
        print(f"\n  What is Pluto classified as today (present)?")
        for a in q_now:
            print(f"    → {a.object_!r}  (conf={a.confidence:.2f}, "
                  f"active={a.is_active})")

        # ── Phase 5: Provenance chain ─────────────────────────────────────────
        section("Phase 5 · Provenance chain — the living-knowledge audit trail")

        chain = qe.provenance_chain("Pluto", AtomicType.CLASSIFICATION)
        print(f"\n  Classification history ({len(chain)} entries, oldest → newest):\n")
        for i, a in enumerate(chain, 1):
            status = "active  " if a.is_active else f"retired "
            until  = a.valid_until[:10] if a.valid_until else "present"
            print(f"    {i}. [{status}] {a.object_:<20}  "
                  f"{a.valid_from[:10]} → {until}  "
                  f"(conf={a.confidence:.2f}, v{a.version})")

        # ── Summary ───────────────────────────────────────────────────────────
        section("Summary")
        print(f"\n  {mg!r}")
        print(f"\n  The metagraph captured Pluto's reclassification as a versioned,")
        print(f"  temporally-indexed belief change — not an overwrite.")
        print(f"  The 1930 'Planet' classification remains queryable at any")
        print(f"  historical timestamp; only the *active* view has updated.\n")


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Use a fresh copy of the database so each run starts clean.
    here     = os.path.dirname(os.path.abspath(__file__))
    src_db   = os.path.join(here, "../data", "graph.s3db")
    demo_dir = tempfile.mkdtemp(prefix="soka_demo_")
    demo_db  = os.path.join(demo_dir, "demo.s3db")

    shutil.copy(src_db, demo_db)
    print(f"  [demo database: {demo_db}]")

    try:
        run_demo(demo_db)
    finally:
        #shutil.rmtree(demo_dir, ignore_errors=True)
        print("done")
