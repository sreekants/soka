# A Calculus of Concepts

A set of production rules that abduce **new primitives (meta-concepts)** from
existing ones in a Lingua Primae metagraph. Grounded against the two databases
`frankenstein_output/graph.s3db` and `dracula_output/graph.s3db`.

---

## 1. Premise

Every arc in the metagraph is a **fact** — one instance of one of the seven
primitives. The hypothesis is that **two or more facts that share a vertex can
be composed to abduce a further fact** that was never written down. That abduced
fact is a *meta‑concept*: knowledge that exists only in the combination.

This is exactly the deliberative move of the paper — *abduction, deduction and
induction over slices of the metagraph* — made concrete as graph joins.

A pleasing self‑reference falls out of it: **each rule below is itself an
Operation primitive.** Its *heuristic* P consumes input primitives (the
`from`/source) and produces an output primitive (the `to`/product). The calculus
is written in the same language it operates on.

## 2. Notation

The seven primitives as predicates (arc `type` in parentheses):

| predicate | primitive | arc | reads as |
|---|---|---|---|
| `has(x, p)` | Attribution (10) | x → p | x **has** property p |
| `isa(x, k)` | Classification (20) | x → k | x **is a** k |
| `rel(x, y ; c)` | Relation (30) | x → y, anchor c | x **relates** y, **by** c |
| `coll(g, m)` | Collection (40) | g → m | collection g **contains** m |
| `den(x, y)` | Denotation (50) | x ↔ y | x **is** y (same referent) |
| `op(s, p ; h)` | Operation (60) | s → p, anchor h | heuristic h **produces** p **from** s |
| `cause(x, y)` | Transition (70) | x → y | x **causes** y |

## 3. The three ways two facts can share a vertex

For two facts `P(a,b)` and `Q(c,d)`, exactly three joins are possible. Each join
generates a different *family* of meta‑concept:

```
   chain       (b = c)     a —P→ b —Q→ d        ⇒  transitivity / hierarchy
   subject     (a = c)     b ←P— a —Q→ d        ⇒  generalization & association
   object      (b = d)     a —P→ b ←Q— c        ⇒  similarity & convergence
```

Plus a fourth, special to the metagraph: the **anchor join**, where many facts
share the *same anchor vertex* `c`/`h` — which reifies that anchor into a class
(Family V).

## 4. Master transformation table

`input` = primitives consumed · `output` = primitive produced · `heuristic` =
the production rule (with inference mode: **D**eduction, **I**nduction,
**A**bduction).

| # | name | input | output | heuristic |
|---|---|---|---|---|
| 1 | Identity Substitution | IS + any *P* | *P* | `den(x,y) ∧ P(y,·) ⇒ P(x,·)` — **D** |
| 2 | Denotation Transitivity | IS + IS | IS | `den(x,y) ∧ den(y,z) ⇒ den(x,z)` — **D** |
| 3 | Subsumption | IS_A + IS_A | IS_A | `isa(x,k) ∧ isa(k,j) ⇒ isa(x,j)` — **D** |
| 4 | Inheritance | IS_A + HAS | HAS | `isa(x,k) ∧ has(k,p) ⇒ has(x,p)` — **D** |
| 5 | Collection Nesting | CONTAINS + CONTAINS | CONTAINS | `coll(g,h) ∧ coll(h,m) ⇒ coll(g,m)` — **D** |
| 6 | Causal Transitivity | CAUSES + CAUSES | CAUSES | `cause(x,y) ∧ cause(y,z) ⇒ cause(x,z)` — **D** |
| 7 | Class Attribution | IS_A + HAS | HAS | `isa(x,k) ∧ has(x,p) ⇒ has(k,p)` — **I** |
| 8 | Class Relation | IS_A + RELATES | RELATES | `isa(x,k) ∧ rel(x,y;c) ⇒ rel(k,y;c)` — **I** |
| 9 | Class Causation | IS_A + CAUSES | CAUSES | `isa(x,k) ∧ cause(x,e) ⇒ cause(k,e)` — **I** |
| 10 | Class Identification | IS_A + IS_A | IS | `isa(x,k) ∧ isa(x,j) ⇒ den(k,j)` — **A** |
| 11 | Property Association | HAS + HAS (subj) | RELATES | `has(x,p) ∧ has(x,q) ⇒ rel(p,q)` — **A** |
| 12 | Shared‑Property Similarity | HAS + HAS (obj) | RELATES | `has(a,p) ∧ has(b,p) ⇒ rel(a,b)` — **A** |
| 13 | Sibling Similarity | IS_A + IS_A (obj) | RELATES | `isa(a,k) ∧ isa(b,k) ⇒ rel(a,b)` — **A** |
| 14 | Common Cause | CAUSES + CAUSES (subj) | RELATES | `cause(x,a) ∧ cause(x,b) ⇒ rel(a,b)` — **A** |
| 15 | Convergent Cause | CAUSES + CAUSES (obj) | RELATES | `cause(a,z) ∧ cause(b,z) ⇒ rel(a,b)` — **A** |
| 16 | Co‑membership | CONTAINS + CONTAINS (obj) | RELATES | `coll(g,m) ∧ coll(h,m) ⇒ rel(g,h)` — **A** |
| 17 | Relation Schema | RELATES ×n (anchor c) | IS_A | `rel(_,_;c) recurs ⇒ isa(c, Relation)` — **I** |
| 18 | Operation Schema | PRODUCES ×n (anchor h) | IS_A | `op(_,_;h) recurs ⇒ isa(h, Operation)` — **I** |
| 19 | Operation Typing | PRODUCES + IS_A | PRODUCES | `op(s,p;h) ∧ isa(p,k) ⇒ op(s,k;h)` — **D** |
| 20 | Operation Consequence | PRODUCES + CAUSES | CAUSES | `op(s,p;h) ∧ cause(p,e) ⇒ cause(h,e)` — **A** |
| 21 | Identity from Similarity | HAS + HAS (obj, ≫1) | IS | `has(a,pᵢ) ∧ has(b,pᵢ) ∀i ⇒ den(a,b)` — **A** |

> **On examples below.** Rules over the dense primitives (Attribution,
> Classification, Relation) are shown with **real corpus firings** (with the SQL
> and the abduced concept). Rules over the sparse primitives (Operation,
> Transition, Denotation) are shown **schematically** in the author's
> `scott/frankenstein` notation, because those layers of the extracted graph are
> thin and noisy; a representative real firing is noted where one exists.

---

## 5. The rules

### Family I — Identity (Denotation is "=")

#### Rule 1 — Identity Substitution
`den(x,y) ∧ P(y,·) ⇒ P(x,·)`  (Deduction; Leibniz's law)

If two names denote one thing, every fact about one is a fact about the other.
This is the engine that lets the graph collapse aliases.

```
arthur   { is godalming }        // den
godalming{ has title }           // has
⇒ arthur { has title }           // substituted
```

#### Rule 2 — Denotation Transitivity
`den(x,y) ∧ den(y,z) ⇒ den(x,z)`  (Deduction)

Identity is transitive; chains of aliases fuse into one identity class.

```
arthur { is godalming }
godalming { is lord-godalming }
⇒ arthur { is lord-godalming }
```

### Family II — Hierarchy (the *chain* join, `b = c`)

#### Rule 3 — Subsumption
`isa(x,k) ∧ isa(k,j) ⇒ isa(x,j)`  (Deduction)

Transitivity of classification builds the type hierarchy.

```
vampire { is-a creature }
creature{ is-a being }
⇒ vampire{ is-a being }
```

#### Rule 4 — Inheritance
`isa(x,k) ∧ has(k,p) ⇒ has(x,p)`  (Deduction)

An instance inherits the attributes of its class — the class→instance direction.

```
man { has mortal }
jonathan { is-a man }
⇒ jonathan { has mortal }
```

#### Rule 5 — Collection Nesting
`coll(g,h) ∧ coll(h,m) ⇒ coll(g,m)`  (Deduction)

Membership flows through nested collections.

```
crew      { contains landing-party }
landing-party { contains quincey }
⇒ crew    { contains quincey }
```

#### Rule 6 — Causal Transitivity
`cause(x,y) ∧ cause(y,z) ⇒ cause(x,z)`  (Deduction)

Chained transitions compress into a single cause→effect fact.

```
bite { causes infection }
infection { causes death }
⇒ bite { causes death }
```
*Corpus note (Dracula): the chain `delay → stake → home` fires literally on the
graph; most extracted causal chains read loosely because Transition is the
sparsest, noisiest primitive (37 arcs in Frankenstein, 55 in Dracula).*

### Family III — Generalization (the *subject* join, `a = c`; induction)

#### Rule 7 — Class Attribution  *(author's rule a)*
`isa(x,k) ∧ has(x,p) ⇒ has(k,p)`  (Induction)

If instances of a class carry a property, lift the property to the class. This
is the rule that turns observation into a class schema.

```
scott       { is-a man,  has lab }
frankenstein{ is-a man,  has lab }
⇒ man       { has lab }            // induced over 2 instances
```

#### Rule 8 — Class Relation
`isa(x,k) ∧ rel(x,y;c) ⇒ rel(k,y;c)`  (Induction)

Lift an instance's relation to its class.

```
dracula { is-a vampire ; dracula —hunts→ lucy }
⇒ vampire —hunts→ lucy
```

#### Rule 9 — Class Causation
`isa(x,k) ∧ cause(x,e) ⇒ cause(k,e)`  (Induction)

Lift an instance's causal power to its class — "garlic repels *vampires*", not
just this one.

```
dracula { is-a vampire ; dracula —recoils-from→ garlic }
⇒ vampire —recoils-from→ garlic
```

### Family IV — Association (the *subject* and *object* joins; abduction)

#### Rule 10 — Class Identification  *(author's rule b)*
`isa(x,k) ∧ isa(x,j) ⇒ den(k,j)`  (Abduction)

When the same things keep being classified two ways, abduce that the two classes
co‑denote (a candidate identity, to be confirmed or demoted).

```
scott       { is-a man, is-a creature }
frankenstein{ is-a man, is-a creature }
⇒ man { is creature }              // abduced class overlap
```
*Corpus note: in the extracted graphs no single entity is asserted both
`is‑a man` and `is‑a creature` (Classification is sparse: 197 / 474 arcs), so the
canonical pair is shown schematically.*

#### Rule 11 — Property Association
`has(x,p) ∧ has(x,q) ⇒ rel(p,q)`  (Abduction)

Properties that keep co‑occurring on the same entities are themselves related.

**Corpus firing (Dracula).**
```sql
SELECT vp.name, vq.name, COUNT(DISTINCT a1.start) AS support
FROM arcs a1 JOIN arcs a2
     ON a2.start = a1.start AND a2.type = 10 AND a1.end < a2.end
JOIN vertices vp ON vp.id = a1.end AND vp.type = 1   -- PROPERTY
JOIN vertices vq ON vq.id = a2.end AND vq.type = 1
WHERE a1.type = 10
GROUP BY a1.end, a2.end HAVING support >= 3 ORDER BY support DESC;
```
⇒ `rel(dear, poor)` — co‑occur on **18** entities (Lucy, Mina, Arthur, Mr,
fellow, girl, mother, …); `rel(young, dear)` on 9; `rel(good, dear)` on 6.
In Frankenstein, `rel(dear, beloved)` over {Elizabeth, sister, cousin, friend}.
The affective vocabulary of each novel emerges as a relational cluster.

#### Rule 12 — Shared‑Property Similarity ★
`has(a,p) ∧ has(b,p) ⇒ rel(a,b)`  (Abduction)

Entities that share attributes are related; the more they share, the stronger.

**Corpus firing (Dracula).**
```sql
SELECT va.name, vb.name, COUNT(DISTINCT a1.end) AS shared,
       group_concat(DISTINCT vp.name) AS via
FROM arcs a1 JOIN arcs a2
     ON a2.end = a1.end AND a2.type = 10 AND a1.start < a2.start
JOIN vertices va ON va.id = a1.start AND va.type = 0   -- ENTITY
JOIN vertices vb ON vb.id = a2.start AND vb.type = 0
JOIN vertices vp ON vp.id = a1.end AND vp.type = 1
WHERE a1.type = 10
GROUP BY a1.start, a2.start HAVING shared >= 3 ORDER BY shared DESC;
```
⇒ `rel(Count, Lucy)` via {eye, room, head, body, paper};
`rel(Mina, Lucy)` via {eye, dear, poor, life};
`rel(Harker, Arthur)` via {presence, hand, arm, silent}.
The graph rediscovers the novel's parallel characters from attributes alone.

#### Rule 13 — Sibling Similarity
`isa(a,k) ∧ isa(b,k) ⇒ rel(a,b)`  (Abduction)

Two members of a class are siblings — an associative, non‑hierarchical link.

```
lucy { is-a victim }     mina { is-a victim }
⇒ lucy ~ mina            // co-classified
```

#### Rule 14 — Common Cause
`cause(x,a) ∧ cause(x,b) ⇒ rel(a,b)`  (Abduction)

Two effects of one cause are correlated (the classic confounder).

```
storm { causes shipwreck }   storm { causes fear }
⇒ shipwreck ~ fear           // correlated via common cause
```

#### Rule 15 — Convergent Cause
`cause(a,z) ∧ cause(b,z) ⇒ rel(a,b)`  (Abduction)

Two causes of one effect are alternatives/accomplices.

**Corpus firing (Dracula):** `cause(road, death)` ∧ `cause(struggle, death)`
⇒ `rel(road, struggle)` — both converge on *death*.

#### Rule 16 — Co‑membership
`coll(g,m) ∧ coll(h,m) ⇒ rel(g,h)`  (Abduction)

Collections sharing a member overlap.

```
hunters { contains mina }   diarists { contains mina }
⇒ hunters ~ diarists
```

### Family V — Reification (the *anchor* join; induction)

#### Rule 17 — Relation Schema ★
`rel(_,_;c)` recurring over many pairs `⇒ isa(c, Relation)`  (Induction)

A relation anchor that links many pairs is no longer incidental — it is a
**relation type** (a schema), promoted from instance to class.

**Corpus firing.** Counting how often each anchor concept `c` qualifies a
Relation:
```sql
SELECT vc.name, COUNT(*) AS pairs
FROM arcs r JOIN vertices vc ON vc.id = r.anchor AND vc.type = 7
WHERE r.type = 30 GROUP BY r.anchor HAVING pairs >= 5 ORDER BY pairs DESC;
```
⇒ Frankenstein: `take`(36), `become`(25), `come`(24), `give`(21), `see`(21);
Dracula: `come`(162), `go`(103), `say`(98), `see`(81), `take`(71).
Each becomes `isa(take, Relation)` etc. — the verb‑relations the texts lean on.

#### Rule 18 — Operation Schema
`op(_,_;h)` recurring over many products `⇒ isa(h, Operation)`  (Induction)

The same heuristic agent producing many things is promoted to an operation type.

```
h=make produces lab, produces fire, produces creature …
⇒ make is-a Operation
```

### Family VI — Operation / Transition composition

#### Rule 19 — Operation Typing
`op(s,p;h) ∧ isa(p,k) ⇒ op(s,k;h)`  (Deduction)

If a heuristic produces a product that is‑a k, it produces k‑things in general.

```
spark { —animate→ creature } ;  creature { is-a being }
⇒ spark animates a being
```

#### Rule 20 — Operation Consequence
`op(s,p;h) ∧ cause(p,e) ⇒ cause(h, e)`  (Abduction)

If an operation's product goes on to cause an effect, the operation itself is a
remote cause — the moral arithmetic of *Frankenstein*.

```
victor { —produces→ creature } ;  creature { causes death }
⇒ victor's act causes death
```

#### Rule 21 — Identity from Similarity ★
`has(a,pᵢ) ∧ has(b,pᵢ)` for *many* i `⇒ den(a,b)`  (Abduction)

The limit of Rule 12: when two entities share *enough* attributes (and nothing
contradicts), abduce that they are the **same** referent — similarity collapses
into denotation. This is how the graph can *discover* an alias the extractor
split.

**Corpus firing (Frankenstein):** `Victor` and `Frankenstein` share the
attribute `dear` across **28** occurrences and never conflict ⇒ `den(Victor,
Frankenstein)` — recovering that they name one man, a fact no single sentence
stated.

---

## Appendix A — The subject‑join permutation matrix

Output meta‑concept of `P(x,A) ∧ Q(x,B) ⇒ R(A,B)` for every ordered pair of
input primitives sharing subject `x`. `—` = no productive abduction.

| P＼Q | HAS | IS_A | RELATES | CONTAINS | IS | PRODUCES | CAUSES |
|---|---|---|---|---|---|---|---|
| **HAS** | RELATES (11) | HAS (7,inv) | RELATES | — | HAS (1) | — | RELATES |
| **IS_A** | HAS (7) | IS / RELATES (10,13) | RELATES (8) | — | IS_A (1) | — | CAUSES (9) |
| **RELATES** | RELATES | RELATES (8,inv) | RELATES | — | RELATES (1) | — | RELATES |
| **CONTAINS** | HAS | — | RELATES | RELATES (16) | CONTAINS (1) | — | — |
| **IS** | HAS (1) | IS_A (1) | RELATES (1) | CONTAINS (1) | IS (2) | PRODUCES (1) | CAUSES (1) |
| **PRODUCES** | — | PRODUCES (19) | — | — | PRODUCES (1) | IS_A (18) | CAUSES (20) |
| **CAUSES** | RELATES | CAUSES (9,inv) | RELATES | — | CAUSES (1) | CAUSES (20,inv) | RELATES (14) |

The `IS` row/column is dense because Denotation is substitution (Rule 1): it
re‑emits whatever it meets. The chain‑join and object‑join give the hierarchy
(Rules 3–6) and similarity (Rules 12–16) families respectively.

## Appendix B — Reproducing the examples

All firings were mined with `ATTACH`‑free single‑DB queries of the shape:

```sql
-- generic two-fact join: share vertex, keep the other two endpoints
SELECT vA.name, vB.name, COUNT(*) AS support
FROM arcs p
JOIN arcs q ON q.<join_col> = p.<join_col>     -- start=start (subj), end=end (obj), end=start (chain)
JOIN vertices vA ON vA.id = p.<free_end>
JOIN vertices vB ON vB.id = q.<free_end>
WHERE p.type = <P> AND q.type = <Q>
GROUP BY vA.id, vB.id
HAVING support >= <θ>          -- θ = abductive confidence threshold
ORDER BY support DESC;
```

Raising θ raises confidence: θ=1 is a single‑witness guess, θ≥3 is a pattern.
Filtering endpoints by `vertices.type` (0 ENTITY … 7 RELATION) keeps each rule
semantically clean. The full probe scripts are `explore_rules.py` and
`clean_examples.py`.
