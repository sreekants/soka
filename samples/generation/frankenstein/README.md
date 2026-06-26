# Frankenstein → Lingua Primae Metagraph

Mary Shelley's *Frankenstein* (Project Gutenberg eBook #84) encoded into the
**Lingua Primae** primitive language of the *Living Knowledge* paper, emitted as
CSV tables importable into the target metagraph database.

Every sentence is assigned an integer **ID** and decomposed into as many of the
seven Lingua Primae primitives as apply. Each primitive is stored as **arc(s)**
sharing `graph_id == sentence ID` (this is the "collection associated with the
sentence ID"). Concept **vertices are deduplicated globally**, so the whole novel
forms one interlinked metagraph — the dense "floret" structure the paper
describes (Appendix C).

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
| `arcs.csv` | primitives as metagraph arcs — schema `(id, graph_id, name, type, start, end, weight, anchor)` |
| `sentences.csv` | reference: `(id, section, text, num_primitives)` — `id` = `graph_id` |
| `arc_types.csv` | the arc-type enumeration (below) |
| `vertex_types.csv` | the vertex-type enumeration (below) |
| `stats.json` | corpus statistics |
| `build_metagraph.py` | the full extraction pipeline (offline, stdlib only) |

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
a metadata vertex φ(e). Two primitives use it:

* **Relation (30):** `start`=subject, `end`=object, `anchor`→ a reified vertex
  (type 7) naming the relation, i.e. the diagram's qualifier **C** linked "by".
* **Operation (60):** `start`=source/material, `end`=product, `anchor`→ the
  agent/heuristic **P** (type 6) — the diagram's square that "produces" the
  transformation. When no explicit material is present, `start` = the agent.

## Vertex type enumeration

| type | code | description |
|---|---|---|
| 0 | ENTITY | an individual thing (proper or concrete): Frankenstein, ship |
| 1 | PROPERTY | an attribute / quality value: wretched, beautiful, cold |
| 2 | CLASS | a kind / category / type: man, creature, monster |
| 3 | COLLECTION | an aggregate / group / set: family, humankind, peasants |
| 4 | STATE | a state / condition (transition endpoint): alive, dead |
| 5 | EVENT | an event / process (causation endpoint): death, storm |
| 6 | HEURISTIC | an operator / production agent P (the Operation square) |
| 7 | RELATION | a reified relation / qualifier concept C (Relation anchor) |

`value` holds each vertex's global degree (incident-arc count) — high-degree
nodes are the hubs of the character florets (man, father, creature, Elizabeth…).
`weight` on arcs is 1.0 (extraction confidence placeholder).

## Methodology

1. **Segment.** Gutenberg boilerplate stripped; text split into 4 letters + 24
   chapters → paragraphs → sentences (abbreviation-aware splitter). 3,340
   sentences, each given a sequential ID.
2. **Tag.** A self-contained rule-based POS tagger: complete closed-class
   lexicons (articles, pronouns, prepositions, conjunctions, auxiliaries,
   modals, adverbs) + an adjective lexicon + morphological suffix rules +
   ~250 irregular-verb forms. No external models or network needed.
3. **Parse.** Sentences split into clauses at conjunctions/relative pronouns;
   greedy noun-phrase chunking; shallow subject–verb–object identification.
4. **Map to primitives.** Copular predicates → Attribution (adj) /
   Classification (a + noun) / Denotation (proper or "the" + noun) / Collection
   (plural / "one of"); `have`/possessives → Attribution; creation verbs →
   Operation; causal verbs and `because` → Transition; remaining transitive
   verbs → Relation (verb reified as anchor).
5. **Assemble metagraph.** Vertices deduplicated by normalized name; arcs grouped
   by sentence ID; anchors set for Relation/Operation.

## Statistics

* 3,340 sentences — 1,967 yielded ≥1 primitive
* 3,195 vertices, 3,286 arcs
* arcs by primitive — Attribution 1,465 · Relation 1,428 · Classification 197 ·
  Denotation 71 · Operation 46 · Collection 42 · Transition 37
* Verified: 0 dangling arc references, 0 self-loops, 0 duplicate vertex names;
  imports cleanly into the target SQLite schema (all 3,286 arcs joinable).

## Importing

```sql
.mode csv
.import --skip 1 vertices.csv vertices
.import --skip 1 arcs.csv arcs
-- read a sentence's primitives back as readable triples:
SELECT s.name AS subject, a.name AS arc, e.name AS object,
       t.code AS primitive, c.name AS anchor
FROM arcs a
JOIN vertices s ON s.id = a.start
JOIN vertices e ON e.id = a.end
LEFT JOIN vertices c ON c.id = a.anchor
JOIN arc_types t ON t.type = a.type
WHERE a.graph_id = 395;   -- "Elizabeth had caught the scarlet fever ..."
```

## Notes & limitations

The encoding is a **deterministic rule-based approximation** (chosen for full,
reproducible, offline coverage of the whole novel), not a hand-curated or
neural parse. Consequences:

* First-person narration is intentionally **not** anchored to a vertex: pronoun
  subjects (I/he/she/they …) are skipped so the metagraph centres on named and
  nominal concepts. Sentences that are purely pronominal yield no primitive.
* POS tagging and lemmatization are heuristic; occasional mis-tags and stem
  artifacts remain in a minority of nodes.
* Transitions/Operations are the sparsest classes — much causation in the novel
  is implicit or spans sentences, which this sentence-local pass does not chase.

Regenerate at any time with: `python3 build_metagraph.py`
