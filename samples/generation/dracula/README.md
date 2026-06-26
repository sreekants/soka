# Dracula → Lingua Primae Metagraph

Bram Stoker's *Dracula* (Project Gutenberg eBook #345) encoded into the
**Lingua Primae** primitive language of the *Living Knowledge* paper, emitted as
CSV tables importable into the target metagraph database. Same method as the
companion Frankenstein build.

Each sentence is assigned an integer **ID** and decomposed into as many of the
seven Lingua Primae primitives as apply. Each primitive is stored as **arc(s)**
sharing `graph_id == sentence ID`. Concept **vertices are deduplicated globally**,
so the whole novel forms one interlinked metagraph.

## The seven primitives (three classes)

| Class | Primitive | Meaning | Example |
|---|---|---|---|
| as it is | **Attribution** | assigns a property to an entity | "Socrates is wise" |
| as it is | **Classification** | places an entity under a kind | "Socrates is a man" |
| in relation to others | **Relation** | association qualified by a third term | "Plato taught by Socrates" |
| in relation to others | **Collection** | membership in an aggregate (0..n) | "Socrates is a Greek" |
| in relation to others | **Denotation** | two names, one referent (identity) | "Leonidas is King" |
| employment of things | **Operation** | a production rule transforming X→Y | "Wood into fire" |
| employment of things | **Transition** | causal dependence between events | "Fire causes smoke" |

## Files

| File | Contents |
|---|---|
| `vertices.csv` | concept nodes — schema `(id, guid, name, type, value)` |
| `arcs.csv` | primitives as metagraph arcs — schema `(id, graph_id, name, type, guid, start, end, weight, anchor)` |
| `sentences.csv` | reference: `(id, section, text, num_primitives)` — `id` = `graph_id` |
| `arc_types.csv` | the arc-type enumeration (below) |
| `vertex_types.csv` | the vertex-type enumeration (below) |
| `stats.json` | corpus statistics |
| `build_dracula.py` | the full extraction pipeline (offline, stdlib only) |

> **Schema note:** per the updated spec, `arcs.csv` now carries a per-arc
> **`guid`** column (UUID-4), positioned between `type` and `start` to match the
> target `arcs(id, graph_id, name, type, guid, start, end, weight, anchor)` table.
> Vertices keep their own `guid`.

## Arc type enumeration

The tens digit identifies the primitive. The canonical (forward) arc is emitted;
the diagram's inverse/dual labels are recorded for completeness.

| type | code | primitive | direction | diagram label |
|---|---|---|---|---|
| 10 | HAS | Attribution | entity → property | "has" (inv. "of" = 11) |
| 20 | IS_A | Classification | instance → class | "is a" (inv. "in" = 21) |
| 30 | RELATES | Relation | subject → object | "relates"; anchor = qualifier C ("by" = 31) |
| 40 | CONTAINS | Collection | collection → member | "contains" (inv. "of []" = 41) |
| 50 | IS | Denotation | instance → instance | "is" (symmetric) |
| 60 | PRODUCES | Operation | source → product | "produce/to"; anchor = heuristic P ("from" = 61) |
| 70 | CAUSES | Transition | cause-event → effect-event | state → state (0..n) |

### The metagraph `anchor` (φ(e))

The schema's `anchor` column realises the metagraph property that an arc carries
a metadata vertex φ(e):

* **Relation (30):** `start`=subject, `end`=object, `anchor`→ a reified vertex
  (type 7) naming the relation — the diagram's qualifier **C** linked "by".
* **Operation (60):** `start`=source/material, `end`=product, `anchor`→ the
  agent/heuristic **P** (type 6) — the diagram's square that "produces" the
  transformation. With no explicit material, `start` = the agent.

## Vertex type enumeration

| type | code | description |
|---|---|---|
| 0 | ENTITY | an individual thing: Dracula, ship, castle |
| 1 | PROPERTY | an attribute / quality: pale, dreadful, cold |
| 2 | CLASS | a kind / category: man, count, vampire |
| 3 | COLLECTION | an aggregate / group: gipsies, wolves, men |
| 4 | STATE | a state / condition (transition endpoint): alive, undead |
| 5 | EVENT | an event / process (causation endpoint): death, storm |
| 6 | HEURISTIC | an operator / production agent P (the Operation square) |
| 7 | RELATION | a reified relation / qualifier concept C (Relation anchor) |

`value` = each vertex's global degree (incident-arc count) — the hubs are the
novel's central concepts (man, Lucy, Count, hand, room, face…). Arc `weight` = 1.0.

## Methodology

1. **Segment.** Gutenberg boilerplate stripped; text split into 27 chapters →
   paragraphs → sentences (abbreviation-aware). 9,100 sentences, sequential IDs.
   (Section labels reflect chapter numbers; Dracula's epistolary diary/letter
   sub-headings fall inside their chapters.)
2. **Tag.** Self-contained rule-based POS tagger: complete closed-class lexicons
   + adjective lexicon + morphological suffix rules + ~280 irregular-verb forms.
   No external models or network.
3. **Parse.** Clause splitting at conjunctions/relatives; greedy noun-phrase
   chunking; shallow subject–verb–object identification.
4. **Map to primitives.** Copular predicates → Attribution / Classification /
   Denotation / Collection; `have`/possessives → Attribution; creation verbs →
   Operation; causal verbs and `because` → Transition; other transitive verbs →
   Relation (verb reified as anchor).
5. **Assemble metagraph.** Vertices deduped by normalized name; arcs grouped by
   sentence ID; anchors set for Relation/Operation; each arc given a UUID guid.

## Statistics

* 9,100 sentences — 4,164 yielded ≥1 primitive
* 4,205 vertices, 6,072 arcs
* arcs by primitive — Attribution 2,866 · Relation 2,352 · Classification 474 ·
  Denotation 151 · Operation 109 · Collection 65 · Transition 55
* Verified: 0 dangling references, 0 self-loops, 0 duplicate vertex names,
  0 duplicate arc GUIDs; imports cleanly into the target SQLite schema
  (all 6,072 arcs joinable).

## Importing

```sql
.mode csv
.import --skip 1 vertices.csv vertices
.import --skip 1 arcs.csv arcs        -- 9 columns incl. guid
SELECT s.name AS subject, a.name AS arc, e.name AS object,
       t.code AS primitive, c.name AS anchor
FROM arcs a
JOIN vertices s ON s.id = a.start
JOIN vertices e ON e.id = a.end
LEFT JOIN vertices c ON c.id = a.anchor
JOIN arc_types t ON t.type = a.type
WHERE a.graph_id = 20;   -- "...the exact locality of the Castle Dracula..."
```

## Notes & limitations

A **deterministic rule-based approximation** (for full, reproducible, offline
coverage of the whole novel), not a hand-curated or neural parse:

* First-person narration is intentionally **not** anchored: pronoun subjects
  (I/he/she/they …) are skipped so the metagraph centres on named and nominal
  concepts. Dracula is epistolary and heavily first-person, so a larger share of
  sentences yield no primitive than in a third-person text.
* POS tagging and lemmatization are heuristic. A minority of Relation edge
  labels (verb concepts) carry stemming artifacts (e.g. "nam" for *naming*),
  since lemmatization is dictionary-free.
* Transition/Operation are the sparsest classes — much causation is implicit or
  spans sentences, which this sentence-local pass does not chase.
* Contraction tokens (don't, I'll, wasn't …) and stray particles were filtered
  out of the vertex set.

Regenerate with: `python3 build_dracula.py`
