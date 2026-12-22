---
title: "Project: A survey of an open problem in complexity theory"
---

Every lesson of this module ended at a frontier: separations nobody can prove, conjectures that would pin down thresholds, barriers
that rule out whole families of proofs. In this project you pick **one** open problem and write the survey you wish had existed when
you started: what exactly is conjectured, why people believe it, what has been proved around it (partial results, special cases,
conditional results, barriers), what the main techniques are and where they get stuck, and what you think the most promising
directions are. Then you **present** it, as a 20-minute talk to an audience that has taken this module. Alongside the text you build a
small **computational companion**: experiments that let a reader touch the problem on small instances. Writing a survey is how
researchers learn a field quickly; done well, it is also the first chapter of a thesis.

## What you'll build

Three deliverables.

1. **The survey** (8 to 15 pages, LaTeX or Markdown with KaTeX), written for a reader who knows this module but not your problem. It
   must state the problem formally, give at least two complete proofs of results that bear on it (your own write-up, not a paraphrase),
   and cite every result by author, year and title.
2. **The talk**: 15 to 20 slides (LaTeX Beamer or any tool), one idea per slide, with the formal statement, one proof sketch done properly,
   one picture of the landscape, and one slide of open questions.
3. **The companion** (`companion.py` or a notebook): two or three experiments on small instances that illustrate a definition, test a
   conjecture on small cases, or measure how a known algorithm or bound behaves. Every experiment prints what it shows and why it matters.

Pick one problem. Good choices, each with the results your survey would be organised around:

| Problem | Formal statement | Results to cover |
|---|---|---|
| Circuit lower bounds for NP | is $\mathsf{NP} \not\subseteq \mathsf{P/poly}$? | Shannon, Karp-Lipton, AC⁰ and monotone bounds, natural proofs, Williams' ACC⁰ theorem |
| Derandomisation | is $\mathsf{BPP} = \mathsf{P}$? is PIT in P? | Adleman, Lautemann, Nisan-Wigderson, Impagliazzo-Wigderson, Kabanets-Impagliazzo, PRIMES in P |
| The Unique Games Conjecture | is UG NP-hard for every $\varepsilon$? | Khot's conjecture, MAX-CUT optimality, subexponential algorithm (Arora-Barak-Steurer), 2-to-2 theorem |
| Graph isomorphism | is GI in P? is it NP-complete? | GNI in AM, Boppana-Håstad-Zachos, Babai's quasipolynomial algorithm, group-theoretic special cases |
| Space versus time | is $\mathsf{L} = \mathsf{P}$? how much space does time-$t$ computation need? | Savitch, Reingold's undirected connectivity, tree evaluation (Cook-Mertz), Williams' square-root space simulation |
| Algebraic complexity | is $\mathsf{VP} \ne \mathsf{VNP}$ (permanent versus determinant)? | Valiant's completeness, depth reduction, the $n^2/2$ determinantal bound, geometric complexity theory |
| The matrix multiplication exponent | is $\omega = 2$? | Strassen, laser method, recent bounds below 2.372, barriers for the laser method |
| Hardness of MCSP | is the minimum circuit size problem NP-hard? | Kabanets-Cai, connections to natural proofs and one-way functions, partial hardness results |

You may choose another problem if it is genuinely open (or was solved recently enough that the story of its solution is the survey, such
as the sensitivity conjecture, solved by Huang in 2019).

## Specification

Your survey must:

1. **State the problem formally**, with every class and every model defined (or referenced precisely to a lesson of this module).
2. **Explain why it matters**: what would follow from each answer, including at least one implication that is a theorem
   ("if the conjecture holds then ..." with proof or precise citation).
3. **Map the known results** in a table or diagram, marking each as unconditional, conditional (on what) or open.
4. **Prove at least two results in full**, in your own words, with every step justified. One may be from this module (for example
   Karp-Lipton or Lautemann) if it is central to your problem; at least one must go beyond the module's lessons.
5. **Discuss the obstacles**: which of the barriers of lesson 7 apply, and what any known proof technique would have to do differently.
6. **Give an outlook**: three or more concrete research questions, each small enough to attempt, with a sentence on why it might be
   tractable.
7. **Cite** every result by authors, year and title, in a bibliography. No result may be stated without a source.

Your talk must fit 20 minutes and leave the audience able to state the problem and the strongest known partial result. Your companion
must run in under a minute and explain its own output.

## Leads

**First step.** Read the two or three most-cited surveys or book chapters on your problem before any research paper. For most of the
problems in the table, the textbook of Arora and Barak (*Computational Complexity: A Modern Approach*) has a chapter; read it, then
follow its bibliographic notes. Make a list of every theorem you meet with a one-line statement, its year and whether it is conditional.
This list becomes your landscape table.

### Lead 1: choose the problem, then narrow it

A survey of "P versus NP" in 12 pages is either shallow or a book. Pick a **slice** you can cover deeply: "circuit lower bounds via the
algorithms-to-lower-bounds connection" rather than "circuit lower bounds".

:::hint
A good test: can you name the three or four papers that every expert on your slice has read? If not, the slice is too broad, or you have
not read enough yet. Ask what the most recent major result was and work backwards from its introduction, which will summarise the
history.
:::

### Lead 2: build the landscape table early

Before writing prose, draw the map: classes or statements as rows, what is known (inclusions, separations, conditional results, oracle
results) as entries, with years. Lesson 1's diagram of separations and lesson 7's "what crosses the barriers" table are models.

:::hint
Use three markers: **proved**, **conditional** (name the assumption: UGC, PRFs exist, $\mathsf{E}$ needs exponential circuits, ...) and
**relativised/algebrised** (true relative to some oracle). Oracle results matter: for nearly every open problem there are oracles going
both ways, and saying so is part of the survey.
:::

### Lead 3: choose the two proofs

The proofs are the heart of the survey: they are where you show you understand the techniques, not just the statements. Pick one proof
that shows a key **technique** of the area and one that shows a key **limit** (a barrier, an oracle, a lower bound against a restricted
model).

:::hint
For derandomisation, a natural pair is "PIT is in coRP (Schwartz-Zippel)" and "a deterministic PIT algorithm implies circuit lower bounds"
(Kabanets-Impagliazzo, simplified to the version you can prove). For UGC: "UGC implies the 0.878 hardness of MAX-CUT, assuming the Majority
is Stablest theorem" as a technique, and "UG has a subexponential algorithm" as a limit. Write each proof first as a list of claims with
one-line justifications, then expand.
:::

### Lead 4: write the companion

Experiments cannot prove complexity results, but they can make definitions concrete and test conjectures on small instances. Choose
experiments where small $n$ is genuinely informative.

:::hint
Ideas by problem. Circuit lower bounds: compute exact minimum formula or circuit sizes for all functions of 3 or 4 variables (lesson 4's
dynamic program) and compare explicit functions with the counting bound. Derandomisation: run PIT on random arithmetic circuits and measure
how small a field still works. UGC: brute-force the value of small unique-games instances and compare with a simple SDP or spectral
relaxation (scipy can solve small eigenvalue problems). Graph isomorphism: compare colour refinement with brute force on regular graphs,
where refinement fails. Space versus time: implement the tree evaluation problem and measure the space used by a recursive algorithm.
:::

The experiment below is a model: it is Shannon's counting argument in miniature, computing the exact distribution of minimum formula
sizes for all 256 functions of three variables and comparing it with the cap that counting formulas puts on the number of easy
functions.

```python run
from itertools import product
from collections import Counter

def min_formula_sizes(n):
    pts = list(product((0, 1), repeat=n))
    full = (1 << len(pts)) - 1
    best, by_size = {}, {1: set()}
    for i in range(n):
        t = sum(1 << k for k, x in enumerate(pts) if x[i])
        for lit in (t, full ^ t):
            best[lit] = 1
            by_size[1].add(lit)
    s = 1
    while len(best) < 2 ** len(pts):
        s += 1
        new = set()
        for a in range(1, s // 2 + 1):
            for f in by_size.get(a, ()):
                for g in by_size.get(s - a, ()):
                    for h in (f & g, f | g):
                        if h not in best:
                            new.add(h)
        for h in new:
            best[h] = s
        by_size[s] = new
    return best

from math import comb

def formulas_at_most(s, n):
    """Counting bound: formulas with t leaves are a binary tree shape (Catalan number), a gate type for
    each of the t - 1 internal nodes, and one of 2n literals for each leaf."""
    return sum(comb(2 * (t - 1), t - 1) // t * 2 ** (t - 1) * (2 * n) ** t for t in range(1, s + 1))

n = 3
best = min_formula_sizes(n)
dist = Counter(best.values())
cumulative = 0
print("leaves  functions  cumulative   counting bound on functions with this many leaves or fewer")
for size in sorted(dist):
    cumulative += dist[size]
    print(f"{size:6} {dist[size]:10} {cumulative:11}   {min(formulas_at_most(size, n), 2 ** 2 ** n):>8}")
print("The bound only caps the count of easy functions; with 2^(2^n) functions in all, it forces")
print("most functions to be hard once n is large, while the exact table shows where n = 3 really stands.")
```

### Lead 5: draft, then cut

Write a full draft, then cut it by a quarter. Every paragraph should either define something, state a result, prove something or say why
a result matters.

:::hint
Read your draft as the reader you specified: someone who has taken this module. Every time you use a term the module did not define,
define it or cut it. Every time you write "it is known that", add the citation. Then ask a classmate to find the weakest proof step.
:::

### Lead 6: turn it into a talk

A talk is not the survey read aloud. Choose **one** story: the question, why it is hard, the best partial answer, and what is next.

:::hint
A structure that works: 2 slides of motivation with a concrete example, 2 of formal statement, 3 of landscape, 6 to 8 on one proof (the
most beautiful one, done properly), 2 on barriers, 2 on open questions. Rehearse with a timer twice. Put every formula you will point at
on a slide; put everything else in your voice.
:::

## How to test

A survey has no unit tests, but it can be checked systematically. Before you submit, run through this list.

| Check | How |
|---|---|
| Every statement is correct | for each theorem in your landscape table, find it stated in its original paper or a textbook and compare quantifiers, constants and assumptions |
| Conditional results are marked | search your text for "implies", "if", "assuming"; every conditional result names its assumption |
| Proofs are complete | for each proof, list its claims; for each claim, point to the line that justifies it; a gap is a claim with no line |
| Definitions precede use | search for every class name and check its first occurrence is a definition or a reference |
| Citations are complete | every result has authors, year and title in the bibliography |
| Companion runs | a fresh run prints its explanations and finishes in under a minute |
| Talk fits | two timed rehearsals under 20 minutes |
| Peer review | a classmate states your problem and its best partial result after your talk; if they cannot, revise the talk |

The most common error in student surveys is **stating a conditional or relativised result as if it were unconditional** ("UGC shows that
...", "vertex cover cannot be approximated within 2"). The second is a proof that silently assumes a stronger hypothesis than the theorem
states. Check both deliberately.

## Stretch goals

* **Reproduce a recent result.** Pick a result from the last few years on your problem and write a self-contained proof of a special case.
* **An original small result.** Prove a toy version of a conjecture: for a restricted model (depth-2 circuits, read-once formulas, small
  alphabets), or a small case checked exhaustively with the companion, stated as a proposition with proof.
* **A formalisation.** State the central definitions and one lemma in a proof assistant such as Lean (theory-481 teaches it) and check the
  lemma.
* **An oracle for your problem.** Construct, or explain the construction of, an oracle relative to which your problem has each answer.
* **Expository video or blog-style notes.** Turn the talk into a 10-minute recorded explanation.

:::challenge Build your own
Once your survey is done, you are at the edge of research. Here are open directions at this level, each with a concrete way in.

1. **Algorithms to lower bounds.** Williams showed that beating brute-force satisfiability for a circuit class implies NEXP lower bounds
   against it. *Lead:* read Williams' paper "Nonuniform ACC circuit lower bounds" and the survey "Algorithms for circuits and circuits for
   algorithms" by the same author; then implement a simple satisfiability algorithm for depth-2 circuits (CNFs) that beats $2^n$ on
   instances with few clauses, and work out what lower bound the connection would give if it were fast enough. First milestone: state the
   connection precisely for one circuit class and check each parameter.
2. **Hardness magnification and MCSP.** Slightly nontrivial lower bounds for variants of the minimum circuit size problem would imply
   major separations. *Lead:* read Oliveira and Santhanam's "Hardness magnification for natural problems"; use lesson 4's exhaustive
   formula-size program to compute MCSP answers for all functions of 3 and 4 variables, and look for structure. First milestone: state one
   magnification theorem and explain why known lower-bound techniques stop just short of what it needs.
3. **Space-efficient simulation of time.** Williams (2025) showed that time-$t$ multitape computation can be simulated in space about
   $\sqrt{t \log t}$, building on Cook and Mertz's algorithm for **tree evaluation**. *Lead:* read Cook and Mertz's "Tree evaluation is in
   space $O(\log n \cdot \log\log n)$", implement the tree evaluation problem and the naive recursive algorithm, measure its space, then try
   to implement the catalytic-computing trick on tiny trees. First milestone: a working tree-evaluation instance generator and two
   algorithms with measured space.
4. **Derandomising PIT for restricted circuits.** Deterministic PIT is known for some restricted classes (read-once branching programs,
   depth-3 circuits with bounded top fan-in). *Lead:* read Saxena's survey "Progress on polynomial identity testing" and implement a
   deterministic test for sparse polynomials (Klivans-Spielman style), comparing it with random evaluation. First milestone: an exact
   characterisation, with proof, of which sparse polynomials your test certifies.
5. **Unique games on small instances.** *Lead:* read Khot's survey "On the Unique Games Conjecture" and generate random unique-games
   instances on expanders and on the noisy hypercube; compute exact values by brute force for tiny instances and compare with the
   eigenvalue bound. First milestone: a table showing when the spectral relaxation is tight and when it is far off, with an explanation.
6. **Proof complexity.** Superpolynomial lower bounds for every propositional proof system would show $\mathsf{NP} \ne \mathsf{coNP}$. *Lead:*
   read the first chapters of Krajíček's *Proof Complexity*; implement resolution, generate pigeonhole formulas, and measure the size of
   resolution refutations found by a simple prover for $n = 3, 4, 5, 6$ pigeons, comparing with Haken's exponential lower bound. First
   milestone: verified refutations and a plot of their sizes.
:::

## Reference design

A survey cannot have a single reference solution, but here is a complete design for one choice, to show the expected depth and structure.
Open it after you have drafted your own outline.

:::solution Show a reference design (derandomisation of polynomial identity testing)
**Title.** *Is randomness necessary for identity testing? A survey of derandomising PIT.*

**Outline (about 12 pages).**

1. *Introduction* (1 page). Freivalds' check and the perfect matching test as motivation; the question "is $\mathsf{PIT} \in \mathsf{P}$?"; why it
   matters: it is the simplest natural problem in coRP not known to be in P, and settling it is tied to circuit lower bounds.
2. *Definitions* (1 page). Arithmetic circuits, size, degree; PIT as a decision problem; coRP, BPP; the black-box and white-box versions;
   hitting sets.
3. *Randomised algorithms* (1.5 pages). **Proof 1:** Schwartz-Zippel, in full. Handling large numbers by reduction modulo a random prime.
   Error reduction and the number of random bits needed.
4. *The landscape* (1.5 pages). Table: PIT in coRP (proved); PRIMES in P (Agrawal-Kayal-Saxena, via an identity test of a special form);
   deterministic PIT for read-once oblivious branching programs, sparse polynomials, depth-3 with bounded top fan-in (proved, with
   citations); hardness versus randomness (conditional on lower bounds); PIT in P implies lower bounds (Kabanets-Impagliazzo).
5. *Hardness versus randomness* (2 pages). Nisan-Wigderson generators described; statement of Impagliazzo-Wigderson; the algebraic
   analogue (Kabanets-Impagliazzo's use of hard polynomials).
6. *Derandomisation implies lower bounds* (2.5 pages). **Proof 2:** a simplified Kabanets-Impagliazzo argument: if PIT is in P then either
   $\mathsf{NEXP} \not\subseteq \mathsf{P/poly}$ or the permanent has no polynomial-size arithmetic circuits; proof organised as a sequence of claims
   (guess a circuit for the permanent, verify it with PIT using the permanent's self-reducibility, derive a collapse that contradicts a
   hierarchy theorem).
7. *Barriers and obstacles* (1 page). Why natural-proofs-style arguments would not suffice for the lower bounds needed; why black-box
   hitting sets for general circuits are equivalent to explicit hard polynomials.
8. *Outlook* (1 page). Three questions: deterministic PIT for depth-4 circuits; better hitting sets for read-once branching programs in
   unknown order; whether the AKS idea generalises.

**Companion experiments.**

* Random arithmetic circuits, two of which compute the same polynomial by different routes (for example an expanded and a factored form);
  the experiment measures the false-positive rate of random evaluation as a function of field size and compares it with $d/|S|$.
* A deterministic hitting set for sparse polynomials (evaluate at powers of a primitive root), compared with random evaluation on sparse and
  dense polynomials.

**Talk (18 slides).** Motivation (matrix product, matchings), 2; statement, 2; landscape, 3; Schwartz-Zippel proof, 3; Kabanets-Impagliazzo
idea, 4; barriers, 2; open questions, 2.

**Self-check against the specification.** Formal statement: section 2. Why it matters, with a proved implication: section 6. Landscape:
section 4. Two full proofs: sections 3 and 6, one beyond the module (Kabanets-Impagliazzo). Obstacles: section 7. Outlook: section 8.
Citations: every result in the table carries authors, year and title.
:::
