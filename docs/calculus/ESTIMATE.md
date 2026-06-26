# Meta-Concept Yield Estimate

How many meta-concepts the [CALCULUS](CALCULUS.md) can abduce from the facts in
each graph. Computed directly from `frankenstein_output/graph.s3db` and
`dracula_output/graph.s3db` (`estimate_metaconcepts.py`).

A **fact** = one arc (a primitive instance). A **meta-concept** = a new fact
abduced by a rule from facts that share a vertex. *FIT* = one pass of the
calculus over the base facts; *BIND* = meta-concepts re-enter the pool and the
rules re-fire.

## FIT — first pass over the base facts

| graph | base facts | rule firings (evidence) | distinct meta-concepts |
|---|---:|---:|---:|
| Frankenstein | 3,286 | 8,147 | **≈ 6,100** |
| Dracula | 6,072 | 35,606 | **≈ 25,800** |
| **Combined** (vertices merged by name) | 9,358 | 60,364 | **≈ 43,900** |

**Combining is super-additive.** 6,100 + 25,800 = 31,900, but the combined graph
yields ≈ 43,900 — an extra **≈ 12,000 (+37%)** meta-concepts that exist only
because the ~1,000 shared concept-vertices (man, eye, dear, poor, night, …)
let a *Frankenstein* fact join a *Dracula* fact. The shared vocabulary is the
bridge; cross-text concepts are the payoff.

Where the yield comes from (combined, distinct): Shared-Property Similarity
≈ 25,200 · Property Association ≈ 11,800 · Class Attribution ≈ 4,400 · Relation
Schema ≈ 930 · Sibling Similarity ≈ 610 · Class Identification ≈ 490. The
attribution-dense rules dominate; the sparse primitives (Operation, Transition)
contribute < 1%.

## BIND — repeated application (the closure)

Re-applying the rules grows the pool geometrically — first-pass multiplier
`f = meta / base ≈` **1.9× (F), 4.3× (D), 4.7× (combined)** — until the space
saturates. Two ceilings bound it:

**Realistic saturation** — the dominant relations (similarity, association,
class-attribution) compound toward *clique closure* on their connected
components. Because those components are dominated by one giant component
(combined: 1,250 of 1,431 attributed entities in a single blob), the closures
are large:

| graph | entity~entity similarity | property~property association | class × property | **realistic total** |
|---|---:|---:|---:|---:|
| Frankenstein | 133,957 | 72,425 | 92,568 | **≈ 0.30 M** |
| Dracula | 358,295 | 187,593 | 235,631 | **≈ 0.78 M** |
| **Combined** | 780,638 | 385,018 | 359,040 | **≈ 1.5 M** |

**Hard ceiling** — every primitive on every ordered vertex pair, `7·|V|²`:
**28.1 M** (F) · **51.9 M** (D) · **97.5 M** (combined). Mostly unreachable.

## Dynamics

Growth is geometric, not literally exponential, and it is **bounded**:

```
pool(k) ≈ base · f^k        until it hits the closure ceiling
```

From the combined base (9,358) at f ≈ 4.7×:
- realistic saturation (≈ 1.5 M) is reached in **≈ 3–4 passes**  — `log_4.7(1.5M/9358) ≈ 3.3`
- the hard 7|V|² ceiling (≈ 97 M) in **≈ 6 passes**.

So the deliberative loop turns ~9 k extracted facts into ~44 k concepts after one
pass and into an order of **10⁶ candidate meta-concepts** at saturation — a
~160× blow-up over the raw facts — most of it the transitive collapse of
similarity. This is exactly why SOKA needs the anomaly/consistency filters: FIT
is cheap, BIND is explosive, and **selection**, not generation, is the scarce
resource.

## Caveats

- Counts use the extracted graphs as-is; extraction noise inflates the sparse
  rules slightly and the dense rules negligibly.
- "Distinct meta-concepts" dedups identical output facts but not *semantically*
  redundant ones; true conceptual novelty is lower, which is the job of the
  consistency filter to prune.
- The realistic-saturation figure sums the three dominant rule closures; smaller
  rules and higher-order cross-products (e.g. similarity-of-similarities) push it
  higher, toward the 7|V|² bound.

*Reproduce:* `python3 estimate_metaconcepts.py`
