# Tools: `toc.py`, spec format, outputs

Contents: 1 Commands · 2 Machine spec · 3 Grammar files · 4 What validation catches · 5 Layout and style · 6 Files and linking

Run as `python <skill>/scripts/toc.py <command>`, where `<skill>` is the directory holding SKILL.md. Exit codes: 0 ok, 1 a check found a problem (mismatch, ambiguity, non-member), 2 invalid input.

## 1. Commands

| Command | Does |
|---|---|
| `render SPEC [--trace W ...] [--out DIR] [--layout L]` | validate, run tests, write `DIR/<name>.html` and `.svg` (default DIR: the spec's folder), print the Markdown report: tuple, full δ-table, traces (default: one accepted and one rejected test word) |
| `trace SPEC W [W ...]` | plain-text traces only, no files (`ε` for the empty word) |
| `check --grammar G` | validate, classify (right regular / linear / context-free), warn about unproductive/unreachable variables and derivation cycles, list short strings |
| `generate --grammar G --max-len N` | every string of L(G) up to length N |
| `derive --grammar G --input W [--trees 2] [--out page.html]` | leftmost derivation(s) as text and TeX, parse-tree page |
| `ambiguity --grammar G [--max-len N] [--out page.html]` | shortest string with two parse trees, or "none up to N" (evidence only) |
| `compare --grammar G (--predicate EXPR \| --spec M.json \| --grammar2 G2) [--max-len N]` | all strings up to N; prints the shortest disagreements |
| `cfg-to-pda --grammar G --out P.json` | Theorem 1.5.3 PDA spec with labelled tests; then `render` it |
| `cfg-to-nfa --grammar G --out N.json` | Lemma 1.2.3 (right-regular grammars only) |
| `fa-to-cfg SPEC [--out G.json]` | Lemma 1.2.2 right-regular grammar from a DFA/NFA |
| `pump --predicate EXPR --word W --k K [--cfl] [--i 0,2]` | try every legal split of W for one pumping length K (regular $xyz$, or $uvxyz$ with `--cfl`); print splits that survive pumping |

Any grammar command accepts `--text "S -> aSb | ε; T -> ..."` instead of `--grammar`. A predicate is a Python expression in `w`, written from the problem statement: `"w.count('a') == w.count('b')"`.

`--layout`: `auto` (default: layered from the start state, or a grid for `product_dfa` with labels `(p, q)`), `layered`, `grid`, `grid_RxC`, `circle`, `linear`.

## 2. Machine spec

```jsonc
{
  "name": "zeros_then_ones",            // output file names
  "type": "pda",                        // dfa | nfa | pda  (aliases: product_dfa, epsilon_nfa)
  "title": "0ⁿ1ⁿ with a stack",         // page heading (plain text)
  "language": "L = \\{ 0^n 1^n : n \\ge 0 \\}",   // TeX, shown as display math
  "alphabet": "01",                     // string of one-character symbols, or a list; never ε
  "stack_alphabet": "0$",               // PDA only
  "acceptance": "final_and_empty",      // PDA: final_and_empty (lecture) | final_state (Sipser) | empty_stack
  "start": "q1",
  "accept": ["q1", "q4"],
  "delta": {                            // FA: {state: {symbol: target | [targets]}}; "0,1" keys allowed; "ε" key for ε-moves
    "q1": [["ε", "ε", "$", "q2"]],       // PDA: [read, pop, push, target]; push is written top first
    "q2": [["0", "ε", "0", "q2"], ["1", "0", "ε", "q3"]],
    "q3": ["1, 0 -> ε q3", "ε, $ -> ε q4"]   // string form also accepted
  },
  "tests": {"accept": ["", "01", "0011"], "reject": ["0", "10", "0101"]},
  "notes": {"q2": "pushing one 0 per 0 read"},      // state meanings, shown on the page
  "labels": {"p0_q1": "(p0, q1)"},                  // display text when ids differ
  "layout": {"q1": [0, 0], "q2": [170, 0]},          // optional coordinates (any units)
  "loops": {"q2": "top"},                            // self-loop side: top | bottom | left | right
  "edges": {"q2->q1": {"curve": 30, "label_offset": 14}}
}
```

- States are inferred from `start`, `accept`, and `delta`; list them in `"states"` only to fix the order (it controls table rows and layout).
- Labels such as `q0`, `q_trap`, `(p0, q1)`, `{q0, q2}` are typeset with subscripts (`q₀`) automatically.
- Multi-character stack symbols (e.g. grammar variables `S1`) go in list form: `["ε", ["S1"], ["a", "S1", "b"], "q"]`.
- PDA search bounds: `stack_limit`, or `stack_limit_base` + `stack_limit_per_symbol`·|w| (default 16 + 2|w|). The report and page say when a rejection was only "within the bound".
- **Turing machine** (`"type": "tm"`):

```jsonc
{"name": "anbn_tm", "type": "tm", "mode": "decide",        // or "compute"
 "alphabet": "ab", "tape_alphabet": "ab#$", "blank": "#",
 "start": "q0", "accept_state": "qacc", "reject_state": "qrej",   // compute mode: "halt": ["h"]
 "labels": {"qacc": "q_acc", "qrej": "q_rej"},
 "delta": {"q0": ["# -> R q1"],
           "q1": ["$ -> R q1", "a -> $,R q2", "# -> S qacc", "b -> S qrej"],
           "q2": [["a,$", "", "R", "q2"], ["b", "$", "R", "q3"]]},     // [read(s), write ("" = keep), move, target]
 "tests": {"accept": ["", "ab"], "reject": ["a", "ba"], "loop": []},
 "step_limit": 20000}
```

  Decide mode starts at $(q_0,\underline{\#}\omega)$ and compute mode at $(q_0,\#\omega\underline{\#})$. `start_tape` (e.g. `"##{w}#"`) with `start_head` (`"first"`, `"last"` or an index) sets any other start, as the building blocks need. Compute-mode tests: `"outputs": {"ab": "abb"}` (final tape $\#y\underline{\#}$), or `"configs": {"ab": "##ab[#]"}` (final tape, head in brackets, trailing blanks omitted). `"hide_reject": true` (deciders) leaves $q_{rej}$ and every move into it out of the diagram — the δ-table and simulator keep them — and the caption says so; use it when reject edges would swamp a large machine. δ must be deterministic. Undefined pairs produce a warning; a decider that reaches one is reported as an implicit reject. Runs end as `accept`, `reject`, `halt`, `stuck`, `loop` (a configuration repeated, so it never halts), or `limit` (the step limit was reached, so it may loop).
- The older verbose format (`states` objects with `is_start`/`is_accept`, `transitions` with `symbols` or `rules`, `test_cases`) is still accepted.

Tests: always include ε, boundary lengths, and near-miss rejects. For a small alphabet, list every word up to length 4–5 that the predicate accepts and a representative set it rejects.

## 3. Grammar files

```
# comments start with '#'; the first left side is the start variable
S -> S1S2
S1 -> aS1b | ε
S2 -> cS2 | ε
```

Uppercase letters and every left-hand side are variables (longest match first, so `S1` is one symbol); everything else is a one-character terminal; `ε` or an empty alternative is the empty string. JSON grammars (`{"start", "rules": {"S": ["aSb", "ε"]}, "test_cases": [...]}`) can declare uppercase terminals.

## 4. What validation catches

- exactly one start state; accept states and targets exist;
- alphabet symbols are single characters, ε is not one of them, all edge and test symbols are in Σ;
- DFA: no ε-moves and exactly one target per (state, symbol) — partial DFAs must route to a trap state;
- PDA: a stack alphabet, reads from Σ ∪ {ε}, pushes/pops of declared stack symbols;
- every test word agrees with the machine.

Passing proves well-formedness and agreement on the listed words, not language equality; the written argument still carries correctness.

## 5. Layout and style

The default layered layout puts states in columns by distance from the start, so most chains, counters, and lecture machines need no coordinates. Use `"layout"` coordinates for anything hand-tuned (product grids, symmetric drawings). Self-loops face away from the centre; edges in both directions curve apart; edges that would cross a state bend around it.

Pages: Newsreader text, KaTeX math (from the jsDelivr CDN; offline the math falls back to readable plain text), light/dark themes following the system with a toggle. The diagram uses the same palette; the active state is highlighted in amber during a run.

## 6. Files and linking

Keep each problem in its own folder in the user's working directory: `toc-out/<problem>/` holding the spec, `<problem>.html`, and `<problem>.svg`. `toc-out/` is git-ignored, so these files stay on the user's machine and are never committed. Link the HTML with its absolute path (the report prints it). For a binary construction name the files `<problem>_m1`, `<problem>_m2`, `<problem>_result`.
