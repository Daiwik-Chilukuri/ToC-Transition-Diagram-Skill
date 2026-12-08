---
name: theory-of-computation
description: Solves, checks, and tutors theory-of-computation problems — DFAs, NFAs, ε-NFAs, product and subset constructions, academic regular expressions, pumping lemmas (regular and context-free) and non-regular / non-context-free proofs, context-free grammars (design, parse trees, ambiguity, regular grammars), pushdown automata, and Turing machines (deciders, computing functions, decidable vs recognizable) — and produces verified interactive diagrams. Use for formal-language and computability coursework, proofs, and practice. Not for debugging programming-language regexes or building compiler parsers.
---

# Theory of computation

Decide the mathematics first; let the tool check it and write the boilerplate. `<skill>` below means the directory containing this file (in this repository: `.agents/skills/theory-of-computation`). The tool is `python <skill>/scripts/toc.py` — Python standard library only.

## Route the task

Open only the reference the problem needs; many questions need none.

| Task | Reference |
|---|---|
| DFA design, invariants, induction proofs | [DFA formalism](references/dfa_formalism_and_proofs.md) |
| Product DFA (∪ ∩ − Δ), complement | [Closure and products](references/closure_and_product_construction.md) |
| NFA, ε-closure, ε-union/concat/star/reversal | [NFAs and ε](references/nfa_and_epsilon_transitions.md) |
| NFA → DFA | [Subset construction](references/subset_construction.md) |
| Regex semantics, regex ↔ automata | [Regular expressions](references/regular_expressions.md) |
| Pumping lemma, nonregularity | [Pumping lemma](references/pumping_lemma_and_nonregularity.md) |
| CFL pumping lemma, non-context-free proofs, CFL non-closure | [CFL pumping](references/cfl_pumping_lemma.md) |
| CFG design, parse trees, ambiguity, regular grammars | [Context-free grammars](references/context_free_grammars.md) |
| PDA design, CFL closure, CFG → PDA | [Pushdown automata](references/pushdown_automata.md) |
| Turing machines: building blocks, functions, deciders, recognizers, variants | [Turing machines](references/turing_machines.md) |
| Practice, hints, checking an attempt | [Practice](references/practice_workflow.md) |
| Lecture page/exercise numbers, known typos | [Lecture context](references/lecture_context.md) |
| Full spec schema, layout, all commands | [Tools](references/tools.md) |

## Workflow

1. Restate Σ, the language, ε behaviour, and the requested representation or method.
2. **Classify before building**: regular, context-free, decidable, or only recognizable. An exercise titled "design an NFA/PDA" is not evidence. Outside the model → give a proof (pumping lemma or closure), never a fictitious machine; a Turing machine can still decide most non-context-free course examples.
3. Construct the machine or grammar, following the method asked for (union: product DFA or fresh-start ε-NFA as requested; CFG → PDA: the lecture's three-state construction).
4. Write the spec to `toc-out/<problem>/<problem>.json` (grammar: `.cfg`) with tests chosen **from the problem statement**, not from your machine.
5. Run **one** command. It validates, runs the tests, writes `<problem>.html` + `.svg` beside the spec, and prints the tuple, the full δ-table, and configuration traces in Markdown with LaTeX:

```bash
python <skill>/scripts/toc.py render toc-out/<problem>/<problem>.json [--trace 0110 ε]
```

   Exit 2 means the spec is wrong (partial DFA, ε in Σ, unknown stack symbol, a test the machine fails); the message says what to fix. Fix and rerun — do not hand-compute tables or traces; paste the report.
6. Answer in the matching format below, link the HTML (absolute path), and mention: type a word, Enter, → to step.

Compact spec (states, coordinates, and layout are inferred):

```json
{"name": "ends_01", "type": "nfa", "title": "Strings ending in 01",
 "language": "L = \\{ w \\in \\{0,1\\}^* : w \\text{ ends in } 01 \\}",
 "alphabet": "01", "start": "q0", "accept": ["q2"],
 "delta": {"q0": {"0": ["q0", "q1"], "1": "q0"}, "q1": {"1": "q2"}},
 "notes": {"q0": "guessing the final 01 has not begun", "q1": "read its 0", "q2": "read 01"},
 "tests": {"accept": ["01", "1101"], "reject": ["", "10", "011"]}}
```

`type` is `dfa`, `nfa` (ε allowed as a symbol key `"ε"`), `pda`, or `tm`.
- **PDA**: add `"stack_alphabet": "0$"` and rows of `[read, pop, push, target]`, e.g. `"q2": [["0", "ε", "0", "q2"], ["1", "0", "ε", "q3"]]` (push strings top first; lecture acceptance = final state **and** empty stack).
- **TM**: `"mode": "decide"` (start $(q_0,\underline{\#}\omega)$, halting states `qacc`/`qrej`) or `"compute"` (start $(q_0,\#\omega\underline{\#})$, `"halt": ["h"]`), `"tape_alphabet": "ab#$"`, and rows like `"q1": ["a -> $,R q2", "b,# -> L q3"]`. Tests: `accept`/`reject`/`loop`, or `"outputs": {"ab": "abb"}` for functions.

Worked examples: `<skill>/examples/`; open one only if you are unsure of the format.

Grammars: `S -> aSb | ε` per line (uppercase = variables). `toc.py compare --grammar G.cfg --predicate "<python expr in w>"` finds the shortest counterexample; `derive --input w --out tree.html` gives leftmost derivations and parse trees; `ambiguity`, `check`, `cfg-to-pda`, `cfg-to-nfa`, `fa-to-cfg` are described in [Tools](references/tools.md).

## Solution formats

- **Finite automaton**: state meanings/invariants; the diagram link; the tuple and complete δ-table and traces (from the report); for NFAs the rejection trace is the active-set trace.
- **PDA**: what the stack stores per state; diagram link; 6-tuple with the acceptance convention; δ entries and an accepting trace with stacks (from the report); why a rejected word has no accepting branch.
- **CFG**: decomposition idea; rules; meaning of each variable; a leftmost derivation/parse tree; soundness and completeness argument; the `compare` result stated as finite evidence.
- **Turing machine**: strategy and the tape invariant after each pass; diagram link; 6-tuple $(Q,\Sigma,\Gamma,\delta,q_0,H)$; δ-table and a trace (from the report); why a decider halts on every input, or what a recognizer does on non-members.
- **Proofs** (nonregularity, non-context-freeness, ambiguity, closure, decidability, correctness): quantifiers in order, the witness, the arbitrary decomposition or both inclusions, the contradiction or invariant. `toc.py pump` checks a pumping witness against every split for one $k$. No diagram needed; likewise for regex-only answers.
- Binary constructions: render both inputs and the result. Unary transformations: original and result when it helps.
- **Practice**: one exercise at a time, wait for the attempt, reveal only the help requested.

Keep answers proportionate: a quick question gets a direct answer; build artifacts when a construction is requested.

## Guardrails

- Rename component states/variables disjointly before combining; keep old ε-edges and rules.
- DFAs are total: dead prefixes go to an explicit trap. Complement only a complete DFA over the stated Σ.
- ε-closure includes its seeds and is applied initially and after every symbol.
- NFA/PDA rejection requires every branch to fail.
- PDAs cannot test for an empty stack: push a bottom marker. Stacks are written top first.
- CFLs are not closed under ∩ or complement; CFL ∩ regular is a CFL.
- TM deciders start with the head on the leftmost square; computing machines start just after the input. Swapping $q_{acc}$/$q_{rej}$ complements deciders only; a recognizer may loop.
- Two parse trees prove ambiguity; a finite search never proves unambiguity. Finite test agreement is evidence, not proof.
- Lecture exercises are a menu, not a to-do list.
