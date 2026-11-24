---
name: automata-pipeline
description: Solves, checks, and tutors theory-of-computation problems — DFAs, NFAs, ε-NFAs, product and subset constructions, academic regular expressions, pumping-lemma and nonregularity proofs, context-free grammars (design, derivations, parse trees, ambiguity, regular grammars), and pushdown automata (design, closure, CFG-to-PDA) — and produces verified interactive diagrams. Use for formal-language coursework, proofs, and practice. Not for debugging programming-language regexes or building compiler parsers.
---

# Automata Pipeline

Pick a mathematically valid construction or proof first; render and test it second. Follow the lecture's notation and any method the user names. Machine diagrams come from `scripts/render_automaton.py`; grammar checks, parse trees, and conversions from `scripts/cfg_tools.py`. Both use only the Python standard library; run them from the repository root.

## Route the task

Read only the references the problem needs (paths relative to this file).

| Task | Reference |
|---|---|
| DFA design, invariants, configurations, induction | [DFA formalism](references/dfa_formalism_and_proofs.md) |
| Product DFA (∪, ∩, −, Δ), complement | [Closure and products](references/closure_and_product_construction.md) |
| NFA semantics, ε-closure, ε-union/concat/star/reversal | [NFAs and ε](references/nfa_and_epsilon_transitions.md) |
| NFA → DFA, reachable subsets | [Subset construction](references/subset_construction.md) |
| Regex semantics, identities, regex ↔ automata | [Regular expressions](references/regular_expressions.md) |
| Pumping lemma, closure-based nonregularity | [Pumping lemma](references/pumping_lemma_and_nonregularity.md) |
| CFG design, derivations, parse trees, ambiguity, regular grammars ↔ NFAs, CFL closure | [Context-free grammars](references/context_free_grammars.md) |
| PDA design, acceptance, CFL ∩ regular, PDA closure, CFG → PDA | [Pushdown automata](references/pushdown_automata.md) |
| Practice, hints, checking a student's answer | [Practice](references/practice_workflow.md) |
| Lecture page/exercise numbers, notation, known typos | [Lecture context](references/lecture_context.md) |
| Spec schema, validation, layouts, linking artifacts | [Rendering](references/rendering_and_artifacts.md) |

## Workflow

Copy this checklist into your working notes for any construction:

```
- [ ] 1. Restate Σ, the language, ε behaviour, and the requested representation/method
- [ ] 2. Classify: regular? context-free? neither? (decide before building anything)
- [ ] 3. Construct, following the requested method and the reference's rules
- [ ] 4. Encode: machine → specs/<name>.json, grammar → specs/<name>.cfg
- [ ] 5. Verify: independent test cases / cfg_tools compare; fix and repeat until clean
- [ ] 6. Render; confirm exit code 0; then present in the matching solution format
```

**Classify first.** An exercise titled "design an NFA/PDA" is not evidence the language fits that model. Nonregular → pumping or closure proof, no finite automaton. Not context-free (e.g. two independent unbounded equalities such as $a^nb^nc^n$) → explain why no PDA/CFG exists; the CFL notes state but do not prove such facts, so label the argument as an extension.

**Respect the requested method.** Union may be a product DFA or a fresh-start ε-NFA; use whichever is asked (default: product for DFA inputs, ε-union for NFA inputs). Grammar design may use closure decomposition or a direct grammar. CFG → PDA uses the lecture's three-state construction unless told otherwise.

**Verify, then render.** The renderer refuses invalid specs (exit 2): non-total or nondeterministic DFAs, ε in the alphabet, undeclared stack symbols, or a `test_case` the machine disagrees with. Write test cases from the problem statement, never from the machine you built. For grammars, `compare` against an independent predicate. Finite agreement is evidence, not proof; the written argument still carries correctness.

```bash
python scripts/render_automaton.py --spec specs/<name>.json --out artifacts/<name>.html --svg artifacts/<name>.svg
python scripts/cfg_tools.py compare --grammar specs/<name>.cfg --predicate "<python expr in w>" --max-len 8
python scripts/cfg_tools.py derive --grammar specs/<name>.cfg --input <w> --out artifacts/<name>_tree.html
python scripts/cfg_tools.py to-pda --grammar specs/<name>.cfg --out specs/<name>_pda.json
python scripts/test_pipeline.py    # after changing scripts or fixtures
```

Other subcommands: `check` (validate/classify, useless variables, cycles), `generate`, `ambiguity`, `to-nfa` (right-regular grammar → NFA), `from-nfa` (NFA/DFA → grammar). Run any script with `--help` for options.

## Solution formats

**Finite automaton** (complete construction):
1. State meanings/invariants (NFA predicates may overlap).
2. Generated interactive diagram, tested.
3. Quintuple $(Q,\Sigma,\delta,s,F)$.
4. Complete transition table — scalar targets for a DFA; sets (∅ allowed) and an ε column for an ε-NFA.
5. Configuration traces: the unique DFA run; for an NFA one accepting witness and an active-set (all-branches) trace for a rejection. Show accepted and rejected strings where both exist.

**PDA**: what the stack stores and what each state means; diagram; 6-tuple with the acceptance convention (lecture: final state **and** empty stack); transition table over (state, $\Sigma_\varepsilon$, $\Gamma_\varepsilon$) with set-valued entries; an accepting configuration trace with stacks shown and an all-branches argument for a rejection.

**CFG**: decomposition idea; quadruple and rules; meaning of each variable; leftmost derivation and parse tree for a member; soundness and completeness argument at the depth requested; the `compare` evidence.

**Proofs** (nonregularity, ambiguity, closure, construction correctness): the lemma or construction instantiated with quantifiers in order, the witness, the arbitrary decomposition or both directions, and the contradiction or invariant. No simulator is needed for a proof or a regex-only answer.

For binary constructions render both inputs and the combined machine; for unary transformations show original and result when it helps. Link only artifacts that exist (absolute paths in a local session, relative paths in repository docs) and give one line on the simulator controls.

**Practice/hints**: follow the practice reference — one exercise at a time, wait for the attempt, reveal only the requested level of help.

## Guardrails

- Rename component states/variables disjointly before combining; keep old ε-edges and rules.
- DFA transitions are total: route dead prefixes to an explicit trap with all-symbol self-loops. Complement only a complete DFA over the stated alphabet.
- ε-closure includes its seeds, handles cycles, and is applied initially and after every symbol.
- NFA/PDA rejection requires every branch to fail; one failing branch proves nothing.
- PDAs have no emptiness test: push a bottom marker. Stacks are written top first.
- CFLs are not closed under intersection or complement; CFL ∩ regular is a CFL.
- Two parse trees (or leftmost derivations) for one string prove ambiguity; finite search never proves unambiguity.
- Unreachable-state removal ≠ minimization; the pumping lemma never proves regularity.
- Source exercises are a menu, not a to-do list; never work through them unprompted.
