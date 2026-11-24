# ToC Transition Diagram Skill

An AI agent skill for theory-of-computation coursework: finite automata, regular expressions, pumping-lemma proofs, context-free grammars, and pushdown automata. It pairs proof-oriented reference notes with standard-library Python tools that **validate** constructions and render them as dark academic diagrams with interactive simulators.

The notes follow two lecture modules: *Finite State Automata and Regular Languages* (`regular_Sept_30.pdf`) and *Context-Free Languages and Pushdown Automata* (`Context_free_Oct_26.pdf`). The PDFs are not bundled; [lecture context](.agents/skills/automata-pipeline/references/lecture_context.md) maps their sections and exercises and records corrections.

## What the skill covers

| Area | Highlights |
|---|---|
| Finite automata | DFA invariants and induction, product constructions, ε-NFA union/concatenation/star/reversal, subset construction |
| Regular expressions | Semantics and identities, regex → ε-NFA, the lecture's $R_{ij}^{(k)}$ recurrence |
| Nonregularity | Pumping-lemma quantifier game, closure reductions |
| Context-free grammars | Design by closure, verified design patterns, parse trees, leftmost derivations, ambiguity, regular grammars ↔ NFAs |
| Pushdown automata | Lecture acceptance (final state + empty stack), design patterns, CFL ∩ regular, union/concatenation/star, CFG → PDA |
| Practice | One exercise at a time, graded hints, answer checking with counterexamples |

## Using it with an agent

The skill lives in `.agents/skills/automata-pipeline/` (entry point `SKILL.md`). `AGENTS.md` holds the repository rules; `CLAUDE.md` and `GEMINI.md` import it, and `.claude/skills/automata-pipeline` links to the same skill so Claude Code discovers it too. Ask naturally, for example:

- "Design a DFA for binary strings whose decimal value is divisible by 3."
- "Is `E → E+E | E×E | (E) | a` ambiguous? Show two parse trees."
- "Convert `S → aS | aA, A → aAb | ε` to a PDA and trace `aaabb`."
- "Quiz me on PDA design, one question at a time."

## Tools

Requires Python 3.10+. Node.js is optional (used only by the test harness to execute the shipped JavaScript simulator).

```bash
# Validate + render a DFA / NFA / ε-NFA / product DFA / PDA spec
python scripts/render_automaton.py --spec scripts/examples/pda_0n1n.json --out artifacts/pda_0n1n.html --svg artifacts/pda_0n1n.svg

# Grammar toolkit
python scripts/cfg_tools.py check     --grammar scripts/examples/grammars/expr_unambiguous.cfg --max-len 5
python scripts/cfg_tools.py compare   --text "S -> aSbS | bSaS | ε" --predicate "w.count('a') == w.count('b')" --max-len 8
python scripts/cfg_tools.py derive    --grammar scripts/examples/grammars/balanced_parens.cfg --input "(())()" --trees 2 --out artifacts/parens.html
python scripts/cfg_tools.py ambiguity --grammar scripts/examples/grammars/expr_ambiguous.cfg --max-len 5
python scripts/cfg_tools.py to-pda    --grammar scripts/examples/grammars/anbn.cfg --out specs/anbn_pda.json
python scripts/cfg_tools.py to-nfa    --grammar scripts/examples/grammars/right_regular_aibj.cfg --out specs/aibj_nfa.json
python scripts/cfg_tools.py from-nfa  --spec scripts/examples/fig1_11_nfa.json

# Full verification
python scripts/test_pipeline.py
```

`render_automaton.py` refuses to render (exit 2, with reasons) when a DFA is partial or nondeterministic, ε appears in the alphabet, a PDA uses undeclared stack symbols, or any `test_case` disagrees with the machine. The HTML simulator steps through the input, highlights active states, shows NFA state sets, and for PDAs lists every reachable configuration `(state, unread input, stack)` plus an accepting witness trace.

`test_pipeline.py` checks every fixture with Python reference simulators **and** with the JavaScript simulator embedded in the generated HTML, round-trips every bundled grammar through CFG → PDA (and regular grammar ↔ NFA), compares the lecture grammars with independent recognizers, and exercises the CLIs.

The spec format is documented in [rendering and artifacts](.agents/skills/automata-pipeline/references/rendering_and_artifacts.md). Minimal PDA edge:

```json
{"from": "q2", "to": "q3", "rules": [{"read": "1", "pop": "0", "push": "ε"}]}
```

## Layout

```
.agents/skills/automata-pipeline/
├── SKILL.md                     entry point: routing, workflow, solution formats, guardrails
├── references/                  one topic per file, loaded on demand
│   ├── dfa_formalism_and_proofs.md      closure_and_product_construction.md
│   ├── nfa_and_epsilon_transitions.md   subset_construction.md
│   ├── regular_expressions.md           pumping_lemma_and_nonregularity.md
│   ├── context_free_grammars.md         pushdown_automata.md
│   ├── practice_workflow.md             lecture_context.md
│   └── rendering_and_artifacts.md
└── evals/evals.json             trigger and behaviour scenarios
scripts/
├── render_automaton.py          validation, SVG, interactive HTML (FA + PDA)
├── cfg_tools.py                 grammar checks, parse trees, conversions
├── test_pipeline.py             verification harness
└── examples/                    lecture machines (*.json) and grammars/ (*.cfg)
specs/, artifacts/               working files and generated output (git-ignored)
```

## License

[MIT](LICENSE) © 2026 Daiwik Chilukuri
