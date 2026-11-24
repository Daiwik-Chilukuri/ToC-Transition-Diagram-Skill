# Rendering, specs, and artifacts

Contents: 1 Commands · 2 Machine spec schema · 3 Validation · 4 Layout · 5 Visual style · 6 Linking artifacts

## 1. Commands

Run from the repository root. Working specs go in `specs/`, generated pages in `artifacts/` (both git-ignored).

```bash
python scripts/render_automaton.py --spec specs/<name>.json --out artifacts/<name>.html --svg artifacts/<name>.svg [--layout auto|linear|circle|grid_RxC]
python scripts/cfg_tools.py derive --grammar specs/<name>.cfg --input <w> --out artifacts/<name>_tree.html --svg artifacts/<name>_tree.svg
python scripts/test_pipeline.py            # all bundled fixtures, plus any specs/*.json
```

The renderer validates the spec and re-runs its `test_cases` before writing anything. Exit codes: 0 written, 1 unreadable spec, 2 invalid spec or a test case the machine disagrees with (the reason is printed). `--no-validate` renders a draft anyway; never link a draft as a solution.

## 2. Machine spec schema

```jsonc
{
  "name": "even_zeros",                 // file-friendly identifier
  "type": "dfa",                        // dfa | product_dfa | nfa | epsilon_nfa | pda
  "title": "DFA for an even number of 0s",
  "subtitle": "L = {w ∈ {0,1}* : #0(w) is even}",
  "alphabet": ["0", "1"],               // single characters; never ε
  "sample_input": "1001",               // preloaded in the simulator
  "width": 720, "height": 320,          // optional canvas size
  "states": [
    {"id": "q_even", "label": "q_even", "x": 240, "y": 160, "is_start": true, "is_accept": true},
    {"id": "q_odd",  "label": "q_odd",  "x": 480, "y": 160}
  ],
  "transitions": [
    {"from": "q_even", "to": "q_even", "symbols": ["1"], "loop": "top"},
    {"from": "q_even", "to": "q_odd",  "symbols": ["0"], "curve": -28},
    {"from": "q_odd",  "to": "q_even", "symbols": ["0"], "curve": -28},
    {"from": "q_odd",  "to": "q_odd",  "symbols": ["1"], "loop": "top"}
  ],
  "test_cases": [{"input": "", "expected": true}, {"input": "0", "expected": false}]
}
```

- **States**: `id` is a unique, safe identifier (`p0_q1`, `q0_q2`, `empty`); `label` is the display text (`(p0, q1)`, `{q0, q2}`, `∅`). Coordinates are optional; without them `--layout` places states.
- **FA transitions**: `symbols` is a list (or comma string). Any spelling of epsilon (`ε`, `eps`, `\epsilon`) becomes ε. NFA `to` may be a list. Optional `curve` (pixels, or a fraction of the edge length when |curve| ≤ 1; sign picks the side), `label_offset`, and `loop` (`top|bottom|left|right`).
- **PDA**: add `"stack_alphabet": ["0", "$"]` and optional `"acceptance"`: `final_and_empty` (lecture default), `final_state` (Sipser), or `empty_stack`. Each edge carries `rules` instead of `symbols`:

```jsonc
{"from": "q2", "to": "q3", "rules": [{"read": "1", "pop": "0", "push": "ε"}]}
{"from": "p",  "to": "q",  "rules": [{"read": "ε", "pop": "ε", "push": ["S", "$"]}]}
```

  `push` strings are written top first (`"0S1"` leaves `0` on top); use a list for multi-character stack symbols (`["S1", "$"]`). Several rules on one edge render as stacked labels `a, β → γ`. Search bounds: `stack_limit` (absolute) or `stack_limit_base` + `stack_limit_per_symbol`·|w| (default 16 + 2|w|).
- **test_cases**: include ε, every accepting branch or acceptance reason, boundary lengths, and near-miss rejects. For small alphabets, label all strings up to length 5–7 with an independent predicate — that is how the bundled fixtures are built.

## 3. Validation

Errors stop rendering:

- exactly one start state; unique ids; endpoints exist;
- alphabet symbols are single characters and exclude ε; transition and test symbols are in the alphabet;
- `dfa`/`product_dfa`: no ε, and exactly one target for every (state, symbol) — so partial DFAs must route to an explicit trap;
- `pda`: `stack_alphabet` present; every rule reads from Σ ∪ {ε} and pops/pushes declared stack symbols;
- every test case agrees with the machine.

Validation proves well-formedness and agreement on listed strings, not language equality. The language argument remains part of the solution.

## 4. Layout

Prefer explicit coordinates for anything you will show; use `--layout` for quick drafts.

- `linear`: states left to right (chains, counters, substring matchers).
- `circle`: states on a circle (modular arithmetic, cyclic counters).
- `grid_RxC`: product machines; row = component-1 state, column = component-2 state (`grid_2x3` for Figure 1.10). Keep unreachable product states in place when showing the full Cartesian product; drop them when showing the reachable part.
- `auto`: keeps explicit coordinates; otherwise grid for product DFAs with 4/6/9 states, circle for 5/7/8 states, linear otherwise.

Edges between the same pair in both directions curve apart automatically; straight edges that would pass through another state are bent. Typical canvas: 140 px between neighbouring states, 26 px state radius (labels grow it), loops on the side facing away from other edges. For PDAs, leave about 17 px per stacked rule above a top loop or below a bottom loop.

## 5. Visual style

Dark canvas `#07090e`; light `#f0f6fc` circle outlines and serif math labels; double circles for accept states; a free-floating start arrow from the left; italic edge labels with a background halo. Colour is reserved for simulation semantics: active `#58a6ff`, accepted `#3fb950`, rejected `#f85149`. Parse trees use the same canvas with white italic variables, blue terminals, and grey ε.

The HTML page embeds the SVG and a dependency-free simulator:

- **Enter/Reset** loads the typed string (blank = ε). **Step** consumes one symbol, **Back** undoes, **Play** animates.
- DFA/NFA: active states glow; the trace shows $(S_i, \text{unread})$ with ε-closures applied; NFAs show state sets.
- PDA: every reachable configuration $(q, \text{unread}, \text{stack})$ is listed; on acceptance one witness computation is printed; a note appears if the stack bound cut the search.

## 6. Linking artifacts

Run the renderer, confirm it exited 0, and link only files that exist. In a local agent session, link the absolute path of the generated HTML; in repository documentation, use relative links. Give one line on controls (type a string, Enter, Step/Back/Play).

For a binary construction, link three artifacts — component 1, component 2, combined machine — named `<problem>_m1`, `<problem>_m2`, `<problem>_product` (or `_union`, `_concat`). For unary transformations (star, reversal, determinization, CFG → PDA) link the original and the result when it helps.
