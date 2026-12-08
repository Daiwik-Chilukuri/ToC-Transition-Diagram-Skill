# ToC Transition Diagram Skill

An AI agent skill for theory-of-computation coursework: finite automata, regular expressions, pumping-lemma proofs (regular and context-free), context-free grammars, pushdown automata, and Turing machines (deciders, computing functions, decidable vs recognizable). It combines proof-oriented reference notes with one standard-library Python tool, `toc.py`, which validates a construction, renders it as a typeset interactive page, and prints the formal tuple, transition table, and traces ready to paste into an answer.

The notes follow three lecture modules: *Finite State Automata and Regular Languages* (`regular_Sept_30.pdf`), *Context-Free Languages and Pushdown Automata* (`Context_free_Oct_28.pdf`), and *Turing Machines and Decidability* (`Turing_machine_Nov_23.pdf`). The PDFs are not bundled; [lecture context](.agents/skills/theory-of-computation/references/lecture_context.md) maps their sections and exercises and records corrections.

## Layout: what is the skill and what is not

```
.agents/skills/theory-of-computation/     ← the skill: copy this folder to reuse it elsewhere
├── SKILL.md                  entry point: routing, workflow, compact spec example, answer formats
├── references/               one topic per file (DFA, NFA, subsets, regex, pumping, CFG, PDA, practice, tools, lecture map)
├── scripts/toc.py            the only command: render, trace, and grammar subcommands
├── scripts/toclib/           library: machine model, simulators, layout, SVG, page builder, grammars
│   └── assets/               page template, CSS, simulator and UI JavaScript
├── examples/                 small format examples (DFA, NFA, PDA, grammar, TM decider, TM function)
└── evals/evals.json          trigger and behaviour scenarios for evaluating the skill
.claude/skills/theory-of-computation → symlink to the same folder (Claude Code discovery)
AGENTS.md                     repository rules; CLAUDE.md and GEMINI.md import it
tests/selftest.py             maintainer checks (not used when answering questions)
tests/fixtures/               lecture machines (finite, pushdown, turing) and grammars
toc-out/                      working files created while answering (git-ignored)
```

### What the AI actually reads

| When | Loaded into the model's context |
|---|---|
| Always | the `name` and `description` lines of `SKILL.md` (~140 tokens) |
| When a question matches | the rest of `SKILL.md` (~2k tokens), including a compact spec example |
| Only if the task needs it | one or two files from `references/` |
| Rarely | a file from `examples/`, if the agent is unsure of the spec format |
| Never (executed, not read) | `scripts/`, `toclib/assets/`, `tests/`, `evals/` |

The tool's output (a Markdown report of tens of lines) is what returns to the model after a render.

### What stays on your machine

Answering a question creates `toc-out/<problem>/` in the current directory, holding the spec the agent wrote, `<problem>.html` (interactive page), and `<problem>.svg` (diagram). `toc-out/` is in `.gitignore`, so it is never committed or pushed; delete it whenever you like. Python's `__pycache__/` is ignored too. Nothing else is written.

## The tool

Requires Python 3.10+. Node.js is optional (the self-test uses it to execute the page's simulator).

```bash
TOC=.agents/skills/theory-of-computation/scripts/toc.py
python $TOC render .agents/skills/theory-of-computation/examples/pda_0n1n.json --out toc-out/demo --trace 0011 0101
python $TOC trace  .agents/skills/theory-of-computation/examples/nfa_ends_01.json 0101 ε
python $TOC check     --text "E -> E+T | T; T -> T*F | F; F -> (E) | a"
python $TOC compare   --text "S -> aSbS | bSaS | ε" --predicate "w.count('a') == w.count('b')" --max-len 8
python $TOC derive    --text "S -> SS | (S) | ε" --input "(())()" --trees 2 --out toc-out/parens/tree.html
python $TOC ambiguity --text "E -> E+E | E*E | (E) | a" --max-len 5
python $TOC cfg-to-pda --text "S -> 0S1 | ε" --out toc-out/anbn/anbn_pda.json
python $TOC fa-to-cfg .agents/skills/theory-of-computation/examples/dfa_even_zeros.json
python $TOC render .agents/skills/theory-of-computation/examples/tm_decider_anbn.json --out toc-out/demo --trace aabb aab
python $TOC pump --cfl --predicate "w.count('a') == w.count('b') == w.count('c')" --word aaabbbccc --k 3
python tests/selftest.py
```

`render` refuses (exit 2, with the reason) partial or nondeterministic DFAs, ε in the alphabet, undeclared stack symbols, nondeterministic Turing machines, and any test the machine gets wrong, so a broken construction never produces a page. Turing machine runs end as accept, reject, output, a provable loop (a repeated configuration), or a step limit. `pump` tries every legal split of a pumping-lemma witness for one $k$ and lists the splits that survive, which catches bad witnesses before they reach a proof. A typical render takes about 50 ms.

A compact spec:

```json
{"name": "even_zeros", "type": "dfa", "title": "Strings with an even number of 0s",
 "language": "L = \\{ w \\in \\{0,1\\}^* : \\#_0(w) \\text{ is even} \\}",
 "alphabet": "01", "start": "q0", "accept": ["q0"],
 "delta": {"q0": {"0": "q1", "1": "q0"}, "q1": {"0": "q0", "1": "q1"}},
 "tests": {"accept": ["", "00", "1010"], "reject": ["0", "10"]}}
```

The full schema (PDA rows, layout hints, labels, notes) is in [tools](.agents/skills/theory-of-computation/references/tools.md).

## The pages

Each page is a single HTML file: an editorial serif layout (Newsreader), math typeset with KaTeX, light and dark themes that follow the system (with a toggle), the state diagram with italic identifiers and real subscripts, a tape-and-trace simulator (keyboard: Enter, ←, →, Space), the formal tuple and δ-table, and state meanings. PDA pages list every reachable configuration and show an accepting computation. Turing machine pages show the whole tape with the head marked and one configuration per step. Grammar pages show leftmost derivations and parse trees. Fonts and KaTeX load from public CDNs; offline, math falls back to readable plain text.

## Self-test

`python tests/selftest.py` checks every fixture and example: validation (including rejection of bad specs), membership with the Python simulators and with the JavaScript simulator shipped in the page (for Turing machines, the full final configuration), every lecture Turing machine against the notes' behaviour, page generation (no raw TeX in fallbacks), grammar languages against independent recognizers, CFG → PDA and grammar ↔ NFA round trips, ambiguity results from the lecture, and CLI exit codes.

## License

[MIT](LICENSE) © 2026 Daiwik Chilukuri
