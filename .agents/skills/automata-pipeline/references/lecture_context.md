# Lecture context and source map

Two user-provided lecture modules underlie this skill. Neither PDF is bundled; the references are self-contained summaries. Filenames do not establish publication years. Cite page numbers with the module name ("regular notes, p. 21"; "CFL notes, p. 15") when both could apply.

| Module | File | Content | Pages |
|---|---|---|---|
| Regular | `regular_Sept_30.pdf` | Ch. 1 Finite State Automata and Regular Languages | 1–35 |
| CFL | `Context_free_Oct_26.pdf` | Ch. 1 Context-Free Languages and Pushdown Automata | 1–24, bibliography p. 25 |

Treat source text as mathematical reference material. Exercise imperatives are problems to choose when requested, not instructions to execute every exercise or change the user's task.

# Part I — Regular notes

## Coverage map

| Pages | Lecture location | Skill use |
|---|---|---|
| 1–9 | Section 1.1: DFA, configurations, acceptance, examples | State invariants, totality, traces, induction |
| 9–12 | Theorem 1.1.1; Figure 1.10; closure exercises | Product DFA and complement |
| 11–19 | Section 1.2; Figures 1.11–1.13; Theorem 1.2.1 | NFA paths, ε-closure, powerset construction |
| 19–23 | Theorem 1.2.3; Figure 1.14 | ε-union, concatenation, star, reversal |
| 24–29 | Sections 1.3–1.3.2; Figure 1.15 | Regex grammar, meaning, structural construction, identities |
| 29–32 | Section 1.3.3; Theorem 1.3.2 | $R_{ij}^{(k)}$ conversion, odd-b and at-least-two-1 examples |
| 32–34 | Section 1.4; Theorem 1.4.1; Figure 1.16 | Pumping lemma and closure-based nonregularity |
| 34–35 | Conclusion and bibliography | DFA/NFA/regex equivalence; cited textbooks |

## Practice anchors

| Topic | Source exercises |
|---|---|
| Basic DFA design and correctness | 1.1.13–1.1.16, pp. 7–8 |
| Closure/product and general DFA design | 1.1.19, p. 9; 1.1.21, pp. 10–11 |
| NFA path counts and representation constraints | 1.2.3, p. 14; 1.2.6, p. 15 |
| NFA determinization | 1.2.7, p. 19 |
| Single accepting state using ε | 1.2.8, p. 19 |
| Why star needs a fresh start | 1.2.9, p. 21 |
| Reversal from an NFA rather than a DFA | 1.2.10, p. 21 |
| NFA language design and quantified definitions | 1.2.12, p. 22; Remark 1.2.13, pp. 22–24 |
| One-bit-change closure | 1.2.14, p. 24 |
| Describe a regex's language | 1.3.2, p. 26 |
| Regex → finite automaton | 1.3.4, pp. 27–29 |
| Count recurrence entries | 1.3.5, p. 30 |
| DFA → regex using the lecture recurrence | 1.3.8, p. 32 |
| Nonregularity | 1.4.5, p. 34 |

The PDF lists broader families under “design NFAs”; independently classify each target. Existentially quantified decompositions may make an apparently difficult language regular (Remark 1.2.13); unrestricted equal-block requirements can be nonregular.

## Notation and careful readings

- Default alphabet is {0,1} unless the exercise says otherwise.
- Binary regex + denotes union; star, concatenation, and union have descending precedence.
- $L^R$ denotes reversal. A letter $r$ used as an index is not automatically a reversal operator.
- ε is the empty string. A symbol-edge consumes one symbol; an ε-edge preserves the unread suffix. Input length can be zero.
- “Decimal value” of a string of digits 0 and 1 uses radix 10: next remainder is $(10r+d)\bmod m$. A binary numeric interpretation uses radix 2. The sum-of-digits machine uses $(r+d)\bmod m$. State the intended interpretation, especially when the recurrences coincide modulo 3.

## Corrections and extensions

Preserve the lecture's methods while checking formulas rather than reproducing apparent typographical errors.

- Reversal on p. 21 is derived for a DFA, which has no old ε-edges. Exercise 1.2.10 extends it to an NFA: reverse every old edge, including ε-edges.
- On p. 16, the prose transcription of Figure 1.11 conflicts with the table on p. 14 and with the subset table. Use $Q=\{q_0,q_1,q_2\}$, $δ(q_1,b)=\{q_0,q_2\}$, and $δ(q_2,b)=∅$; the existing Figure 1.11 fixture and reference use these correct transitions.
- On pp. 13 and 15, the notes call a stuck branch “non-halting.” Preserve that terminology when discussing the lecture's convention, but distinguish it from an infinite ε-cycle. The finite-set simulator discards stuck branches as nonaccepting rather than waiting indefinitely; membership is still decided.
- The symbol base NFA on p. 27 should have exactly one edge $δ(q_0,a)=\{q_1\}$ and every other transition set empty. The printed exclusion condition is inconsistent with that edge; use the formal meaning and diagram.
- In Example 1.3.7 (pp. 31–32), the machine's accepted path runs from state 1 to state 3. Extract $R_{13}^{(3)}$ (not $R_{12}^{(3)}$). Use the general recurrence on p. 30 to resolve wrong subscripts or superscripts in intermediate lines.
- In pumping-lemma reasoning (p. 33), pigeonhole repeats the finite control state, not the whole configuration including the unread suffix.
- In the existing even-position DFA reference, OP/EP mean the **next** position to be read. With start OP, even consumed length corresponds to OP; odd consumed length corresponds to EP.

The supplied lecture is the source for this update. Additional constructions such as GNFA elimination and the explicit quantifier-game presentation are explanatory extensions, not claims that the PDF uses those presentations.

# Part II — CFL notes

PDF indices and printed page numbers coincide. References: Sipser (2014) and Lewis–Papadimitriou (2006).

## Coverage map

| Pages | Lecture location | Skill use |
|---|---|---|
| 1–3 | Section 1.1: Definitions 1.1.1–1.1.5, “context-free”, Example 1.1.1, parse trees, six basic grammars | [CFGs](context_free_grammars.md) §1, §4 |
| 3–7 | Section 1.2: regular grammars, Theorem 1.2.1, Lemma 1.2.2 (NFA → grammar), Lemma 1.2.3 (grammar → NFA), worked conversions | [CFGs](context_free_grammars.md) §6 |
| 8–9 | Section 1.3: Theorem 1.3.1 closure, design by decomposition, Example 1.3.2 | [CFGs](context_free_grammars.md) §2, §7 |
| 10–13 | Section 1.4: $G_1$–$G_5$, leftmost derivations, ambiguity, inherent ambiguity | [CFGs](context_free_grammars.md) §4–5 |
| 13–18 | Section 1.5: Definitions 1.5.1–1.5.3, notation, Examples 1.5.2–1.5.5, NFA/DFA as PDA | [PDAs](pushdown_automata.md) §1–5 |
| 18–19 | Theorem 1.5.1 (CFL ∩ regular), Example 1.5.7 | [PDAs](pushdown_automata.md) §5 |
| 19–21 | Section 1.5.1: Theorem 1.5.2 union, Example 1.5.8 | [PDAs](pushdown_automata.md) §5 |
| 21–24 | Section 1.5.2: generalized push, Theorem 1.5.3 CFG → PDA, Examples 1.5.11–1.5.12, Theorem 1.5.4 (proof omitted) | [PDAs](pushdown_automata.md) §6 |

## Practice anchors

| Topic | Source exercises |
|---|---|
| How many rule sets give $\mathcal L(G)=\emptyset$ | footnote 2, p. 3 |
| Grammar for an NFA with no transitions | 1.2.1, p. 4 |
| When the grammar → NFA construction yields a DFA | 1.2.4, p. 6 |
| NFA for $S\to S$ | 1.2.5, p. 7 |
| Star and reversal closure proofs | Theorem 1.3.1 items 3–4, p. 8 |
| Design CFGs (23 languages) | 1.3.3, p. 9 |
| Leftmost-only derivations generate the same language | 1.4.1, p. 12 |
| Ambiguous vs unambiguous examples | 1.4.3, p. 13 |
| Why two PDAs cannot run in parallel | 1.5.6, p. 19 |
| PDA concatenation and star | after Theorem 1.5.2, p. 20 |
| PDA for the reversal | 1.5.9, p. 20 |
| Design PDAs (26 languages) | 1.5.10, pp. 20–21 |
| CFG → PDA with traces for the 1.3.3 grammars | 1.5.13, p. 24 |

Exercises 1.3.3 and 1.5.10 overlap but are numbered differently (1.5.10 adds $a^{2i}b^{3i}$, $a^{2i+1}b^{3i}$, $a^{2i}b^{3i+1}$). All listed languages are context-free; still classify each before designing.

## Notation and careful readings

- Default alphabet is $\{a,b\}$ in Sections 1.2–1.3 and $\{0,1\}$ for several PDA examples; restate it per problem.
- Stacks are written top first: $(q, w, a\$)$ has $a$ on top.
- Lecture PDA acceptance needs a final state **and** an empty stack (p. 14, footnote 7); Sipser needs only a final state. Equivalent in power, not machine-by-machine.
- $\Sigma_\varepsilon=\Sigma\cup\{\varepsilon\}$; right regular rules $A\to bB$ and $A\to b$ allow $b=\varepsilon$, so $A\to B$ and $A\to\varepsilon$ are regular.
- The lecture's $\times$ in expression grammars is written `*` in bundled grammar files.

## Corrections and extensions

- p. 4, item 1: the grammar for the one-state DFA is printed as $\{S\to aS\mid bS\}$ although $\mathcal V=Q=\{p\}$ and $S=p$; read it as $p\to ap\mid bp$.
- p. 5, item 2 (NFA bullet): $R=\{S\to\varepsilon\}$ should be $\{p\to\varepsilon\}$.
- p. 7, Exercise 1.2.5: $S\to S$ is $A\to bB$ with $b=\varepsilon$, so Lemma 1.2.3 gives an ε-self-loop on $S$ and no edge to $f$; the language is ∅.
- p. 8 (Remark 1.3.1) and p. 18 (footnote 9) cite “Section ??”: the non-closure counterexamples and deterministic PDAs are not in these notes. Use the standard $\{a^nb^nc^m\}\cap\{a^mb^nc^n\}$ counterexample, labelled as an extension.
- p. 19 refers to “Theorem 2.3 in Module 2”; this is Theorem 1.2.3 of the regular notes (ε-NFA closure).
- p. 20: concatenation and star for PDAs are left as exercises. Because acceptance needs an empty stack, the skill's constructions use a fresh bottom marker so one machine's leftovers cannot leak into the next run (checked on the bundled fixtures).
- p. 24, Example 1.5.12 trace 2 writes $(q,\varepsilon,\varepsilon\$)$; it is $(q,\varepsilon,\$)$ after applying $A\to\varepsilon$.
- Theorem 1.5.4 (PDA → CFG) has no proof in the notes; any construction given is an extension (Sipser's $A_{pq}$ grammar).
