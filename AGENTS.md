# Theory-of-computation coursework

Use the `automata-pipeline` skill for formal-language questions: DFA/NFA/ε-NFA design and conversion, academic regular expressions, pumping-lemma proofs, context-free grammars (design, parse trees, ambiguity, regular grammars), and pushdown automata. Start at `.agents/skills/automata-pipeline/SKILL.md` and read only the references the task needs.

## Non-negotiables

- Classify the language (regular / context-free / neither) before building a machine or grammar. For a language outside the requested model, give a proof, never a fictitious machine.
- Follow the method the user or exercise names. Rename components disjointly before combining them.
- Write `test_cases` and `compare` predicates from the problem statement, independently of your construction.
- Render with `scripts/render_automaton.py`; it validates the spec and test cases and exits 2 on any problem. Link only artifacts it actually wrote.
- Full machine solutions include state meanings, the generated diagram, the tuple, a complete transition table, and configuration traces (accepted and rejected). Proofs and regex-only answers do not need a simulator.
- Practice mode: one exercise at a time; wait for the attempt; reveal only the help requested.
- After editing anything in `scripts/`, run `python scripts/test_pipeline.py` and keep it green.

## Repository map

- `.agents/skills/automata-pipeline/` — skill entry point and references
- `scripts/render_automaton.py` — spec validation, SVG + interactive HTML for FA/PDA
- `scripts/cfg_tools.py` — grammar checks, parse trees, ambiguity search, CFG→PDA, grammar↔NFA
- `scripts/test_pipeline.py` — verification harness (Python and Node simulators, grammar round trips)
- `scripts/examples/` — lecture fixtures (machines) and `grammars/`
- `specs/`, `artifacts/` — working inputs and generated outputs (git-ignored)
