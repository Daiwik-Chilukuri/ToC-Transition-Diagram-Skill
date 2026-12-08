# Theory-of-computation coursework

Use the `theory-of-computation` skill for formal-language and computability questions: DFA/NFA/ε-NFA design and conversion, academic regular expressions, pumping-lemma proofs (regular and context-free), context-free grammars (design, parse trees, ambiguity, regular grammars), pushdown automata, and Turing machines (deciders, computing functions, decidable vs recognizable). Start at `.agents/skills/theory-of-computation/SKILL.md` and open only the references the task needs.

## Non-negotiables

- Classify the language (regular / context-free / decidable / recognizable) before building anything. Outside the requested model → proof, never a fictitious machine.
- Follow the method the user or exercise names. Rename components disjointly before combining them.
- Write tests and `compare` predicates from the problem statement, independently of your construction.
- Build machines with one call: `python .agents/skills/theory-of-computation/scripts/toc.py render toc-out/<problem>/<problem>.json`. It validates, runs the tests, writes the page, and prints the tuple, δ-table, and traces — paste those instead of deriving them by hand. Exit 2 means fix the spec.
- Full machine solutions: state meanings, diagram link, tuple, complete table, accepted and rejected traces. Proofs and regex-only answers need no diagram.
- Practice mode: one exercise at a time; wait for the attempt; reveal only the help requested.
- After editing the skill's `scripts/`, run `python tests/selftest.py` and keep it green.

## Repository map

- `.agents/skills/theory-of-computation/` — the skill (everything an agent needs): `SKILL.md`, `references/`, `scripts/toc.py` + `scripts/toclib/`, `examples/`
- `tests/` — maintainer self-test and lecture fixtures (not needed to answer questions)
- `toc-out/` — per-problem working files created while answering (git-ignored, stays local)
