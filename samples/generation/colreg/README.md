# COLREG → Lingua Primae Metagraph

The 1972 *Convention on the International Regulations for Preventing Collisions
at Sea* (COLREG, UN Treaty Series No. 15824) encoded into a Lingua Primae
metagraph, using the **authoritative encoding from the task spec** (vertex types
10–80, arc types 10–70). CSVs import directly into the target metagraph database.

## Encoding (as specified — not the earlier 0–7 scheme)

**Vertex kinds** (`vertices.type`, multiples of ten):
`10 ENTITY · 20 PROPERTY · 30 CLASS · 40 COLLECTION · 50 STATE · 60 EVENT ·
70 HEURISTIC · 80 RELATION`

**Arc primitives** (`arcs.type`, multiples of ten):
`10 HAS · 20 IS_A · 30 RELATES · 40 CONTAINS · 50 IS · 60 PRODUCES · 70 CAUSES`

Only the seven forward directions are emitted (inverses OF/IN/BY/OF_SET/FROM are
not used). The `anchor` column holds the qualifier vertex id for **Relation (30)**
(a RELATION‑80 verb concept) and **Operation (60)** (a HEURISTIC‑70 operator); all
other arcs leave it empty.

## Files

| file | schema |
|---|---|
| `sentences.csv` | `id, section, text, num_primitives` |
| `vertices.csv` | `id, guid, name, type, value` |
| `arcs.csv` | `id, graph_id, name, type, guid, start, end, weight, anchor` |
| `vertex_types.csv` | `type, code, description` |
| `arc_types.csv` | `type, code, primitive, direction, anchor` |
| `stats.json` | corpus statistics |
| `colreg_build.py` / `colreg_clean.py` | pipeline + cleanup (offline, stdlib) |

## Key conventions

- **Vertices are global, deduplicated by name.** One vertex per distinct
  concept name; proper nouns verbatim, common nouns/adjectives/verbs
  lemmatised + lower‑cased. `type` is the most specific applicable kind.
- **`value` = number of textual mentions** (token occurrences), not degree —
  e.g. `vessel` = 430, `light` = 330, `metre` = 140.
- **Arcs are one row per occurrence, not deduplicated.** Each primitive instance
  in a sentence is its own row; `graph_id` = the sentence id it came from.
- **Anchors are shared vertices.** The same verb (`prescribe`, `follow`) anchors
  many Relation arcs, so recurring anchors act as relation *types*.

## Statistics

- 806 sentences (363 with ≥1 primitive); 678 vertices; 578 arcs.
- arcs by primitive — Relation 277 · Attribution 199 · Classification 35 ·
  Transition 29 · Operation 23 · Denotation 10 · Collection 5.
- vertices by kind — ENTITY 461 · RELATION 87 · PROPERTY 79 · CLASS 28 ·
  EVENT 17 · COLLECTION 5 · HEURISTIC 1.
- Verified: 0 dangling references, 0 self‑loops, all 578 arcs joinable; imports
  cleanly into the target SQLite schema. Type codes confined to the authoritative
  ranges.

## Notes

- **Anchor‑kind homographs.** ~15% of Relation/Operation anchors point to a
  vertex whose stored kind is not 80/70 (e.g. `signal`, `follow`, `whistle`,
  `metre`). This is the *intended* consequence of global name‑dedup: COLREG is
  rich in noun/verb homographs, and one‑vertex‑per‑name means the concept keeps
  its most‑specific kind (often ENTITY) while still serving as an anchor. The
  arc's `anchor` id is correct; only the anchored vertex's `type` reflects the
  homograph.
- **Deontic gap.** COLREG is dominated by obligation ("*shall*"). Lingua Primae
  has no deontic primitive (the paper notes normativity as a known gap, §4.3), so
  "shall"‑clauses are approximated as Relation/Operation over their main verb.
- Extraction is a deterministic offline rule‑based pass over OCR'd treaty text;
  a minority of type assignments and lemmas are heuristic. Regenerate with
  `python3 colreg_build.py && python3 colreg_clean.py`.
