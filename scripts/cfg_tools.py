#!/usr/bin/env python3
"""
cfg_tools.py — context-free grammar checks and conversions (stdlib only).

Grammar files
  Text (.cfg/.txt):   S -> 0S1 | ε        one variable per line, '#' comments,
                      first left-hand side is the start variable, '->' or '→'.
  JSON:               {"start": "S", "variables": [...], "terminals": [...],
                       "rules": {"S": ["0S1", "ε"]}, "test_cases": [...]}
  Right-hand sides are split by longest match against variable names (so S1
  stays one symbol); every other character is a single terminal. ε, eps, or an
  empty alternative is the empty string. A RHS may also be a list of symbols.

Commands
  check      validate, classify, flag useless variables/cycles, run test_cases
  generate   list every generated string up to --max-len
  derive     leftmost derivation(s) + parse tree(s) for --input (HTML/SVG)
  ambiguity  search for a string with two parse trees up to --max-len
  compare    compare L(G) with a machine spec, a predicate, or another grammar
  to-pda     Theorem 1.5.3 CFG -> PDA spec (renderable)
  to-nfa     Lemma 1.2.3 right-regular grammar -> NFA spec
  from-nfa   Lemma 1.2.2 NFA/DFA spec -> right-regular grammar

Exit codes: 0 ok, 1 check/comparison found a problem, 2 invalid input.
"""

import argparse
import html
import itertools
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_automaton import is_epsilon, simulate, tokenize  # noqa: E402

EPS = "ε"


class GrammarError(ValueError):
    pass


# -----------------------------------------------------------------------------
# Grammar model
# -----------------------------------------------------------------------------
class Grammar:
    def __init__(self, variables, terminals, start, rules, name="grammar", test_cases=None, title=None):
        self.variables = list(variables)
        self.terminals = list(terminals)
        self.start = start
        self.rules = [(a, tuple(r)) for a, r in rules]
        self.name = name
        self.title = title or name
        self.test_cases = test_cases or []
        self.by_lhs = {v: [r for a, r in self.rules if a == v] for v in self.variables}
        self._validate()

    def _validate(self):
        problems = []
        vset, tset = set(self.variables), set(self.terminals)
        if self.start not in vset:
            problems.append(f"start variable '{self.start}' is not a variable")
        clash = vset & tset
        if clash:
            problems.append(f"symbols used as both variable and terminal: {sorted(clash)}")
        for t in self.terminals:
            if len(t) != 1 or is_epsilon(t):
                problems.append(f"terminal '{t}' must be one character and not ε")
        for a, rhs in self.rules:
            if a not in vset:
                problems.append(f"rule {a} -> {self.fmt(rhs)}: left side is not a variable")
            for x in rhs:
                if x not in vset and x not in tset:
                    problems.append(f"rule {a} -> {self.fmt(rhs)}: unknown symbol '{x}'")
        if problems:
            raise GrammarError("; ".join(problems))

    def is_var(self, x):
        return x in self.by_lhs

    @staticmethod
    def fmt(seq):
        if not seq:
            return EPS
        return ("" if all(len(x) == 1 for x in seq) else " ").join(seq)

    def rules_text(self):
        lines = []
        for v in self.variables:
            alts = self.by_lhs.get(v, [])
            if alts:
                lines.append(f"{v} → " + " | ".join(self.fmt(r) for r in alts))
        return lines

    def quadruple(self):
        return (f"G = (V = {{{', '.join(self.variables)}}}, Σ = {{{', '.join(self.terminals)}}}, "
                f"R, S = {self.start})")

    # --- static analysis -----------------------------------------------------
    def nullable(self):
        out, changed = set(), True
        while changed:
            changed = False
            for a, rhs in self.rules:
                if a not in out and all(x in out for x in rhs):
                    out.add(a)
                    changed = True
        return out

    def productive(self):
        out, changed = set(), True
        while changed:
            changed = False
            for a, rhs in self.rules:
                if a not in out and all(x in out or not self.is_var(x) for x in rhs):
                    out.add(a)
                    changed = True
        return out

    def reachable(self):
        out, todo = {self.start}, [self.start]
        while todo:
            for rhs in self.by_lhs.get(todo.pop(), []):
                for x in rhs:
                    if self.is_var(x) and x not in out:
                        out.add(x)
                        todo.append(x)
        return out

    def cyclic_variables(self):
        """Variables A with A ⇒+ A (unit/nullable cycles): such strings have infinitely many parse trees."""
        nul = self.nullable()
        edges = {v: set() for v in self.variables}
        for a, rhs in self.rules:
            for k, x in enumerate(rhs):
                if self.is_var(x) and all(y in nul for i, y in enumerate(rhs) if i != k):
                    edges[a].add(x)
        cyclic = set()
        for v in self.variables:
            seen, todo = set(), list(edges[v])
            while todo:
                y = todo.pop()
                if y == v:
                    cyclic.add(v)
                    break
                if y not in seen:
                    seen.add(y)
                    todo.extend(edges[y])
        return cyclic

    def classify(self):
        def right_regular(rhs):
            return (len(rhs) <= 1) or (len(rhs) == 2 and not self.is_var(rhs[0]) and self.is_var(rhs[1]))

        def left_regular(rhs):
            return (len(rhs) <= 1) or (len(rhs) == 2 and self.is_var(rhs[0]) and not self.is_var(rhs[1]))

        if all(right_regular(r) for _, r in self.rules):
            return "right regular (Definition 1.2.1): generates a regular language"
        if all(left_regular(r) for _, r in self.rules):
            return "left regular: generates a regular language"
        if all(sum(self.is_var(x) for x in r) <= 1 for _, r in self.rules):
            return "linear (at most one variable per right-hand side); not in regular-grammar form"
        return "context-free (not linear)"


def _split_alternatives(text):
    return [alt.strip() for alt in text.split("|")]


def parse_grammar_text(text, name="grammar"):
    entries = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        for arrow in ("->", "→", "::="):
            if arrow in line:
                lhs, rhs = line.split(arrow, 1)
                break
        else:
            raise GrammarError(f"line without '->': {raw!r}")
        entries.append((lhs.strip(), _split_alternatives(rhs)))
    if not entries:
        raise GrammarError("grammar has no rules")
    variables = []
    for lhs, _ in entries:
        if not lhs:
            raise GrammarError("empty left-hand side")
        if lhs not in variables:
            variables.append(lhs)
    rules, terminals = [], []
    for lhs, alts in entries:
        for alt in alts:
            toks = tokenize(alt, variables)
            rules.append((lhs, toks))
            for x in toks:
                if x not in variables and x not in terminals:
                    if "A" <= x <= "Z":
                        raise GrammarError(f"variable '{x}' has no rules (uppercase letters are variables in the text "
                                           f"format; add '{x} -> ...', or use JSON to declare an uppercase terminal)")
                    terminals.append(x)
    return Grammar(variables, sorted(terminals), entries[0][0], rules, name=name)


def grammar_from_dict(d, name="grammar"):
    raw_rules = d.get("rules")
    if isinstance(raw_rules, str):
        g = parse_grammar_text(raw_rules, name)
        rules, variables, terminals, start = g.rules, g.variables, g.terminals, g.start
    else:
        if isinstance(raw_rules, dict):
            pairs = [(a, alt) for a, alts in raw_rules.items() for alt in (alts if isinstance(alts, list) else _split_alternatives(alts))]
        elif isinstance(raw_rules, list):
            pairs = [(r[0], r[1]) for r in raw_rules]
        else:
            raise GrammarError("'rules' must be an object, list, or text")
        variables = d.get("variables") or list(dict.fromkeys(a for a, _ in pairs))
        rules = [(a, tokenize(alt, variables)) for a, alt in pairs]
        terminals = d.get("terminals") or sorted({x for _, r in rules for x in r if x not in variables})
        start = d.get("start", variables[0])
    return Grammar(variables, d.get("terminals", terminals), d.get("start", start), rules,
                   name=d.get("name", name), test_cases=d.get("test_cases", []), title=d.get("title"))


def load_grammar(path=None, text=None):
    if text is not None:
        return parse_grammar_text(text.replace(";", "\n"), "inline")
    name = os.path.splitext(os.path.basename(path))[0]
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    if path.endswith(".json"):
        return grammar_from_dict(json.loads(content), name)
    return parse_grammar_text(content, name)


# -----------------------------------------------------------------------------
# Language generation and parsing
# -----------------------------------------------------------------------------
def generate(g, max_len):
    """All strings in L(G) of length ≤ max_len (least fixpoint, length-bounded)."""
    lang = {v: set() for v in g.variables}

    def strings_of(x):
        return lang[x] if g.is_var(x) else {x}

    changed = True
    while changed:
        changed = False
        for a, rhs in g.rules:
            combos = {""}
            for x in rhs:
                combos = {u + v for u in combos for v in strings_of(x) if len(u) + len(v) <= max_len}
                if not combos:
                    break
            new = combos - lang[a]
            if new:
                lang[a] |= new
                changed = True
    return lang[g.start]


class Parser:
    """Exact recognizer, parse-tree counter, and tree enumerator for one word."""

    def __init__(self, g, word):
        self.g, self.w, self.n = g, word, len(word)
        self.derivable = self._fixpoint()
        self._count_memo, self._trees_memo = {}, {}

    def _seq_ok(self, rhs, i, j, table):
        if not rhs:
            return i == j
        x, rest = rhs[0], rhs[1:]
        if not self.g.is_var(x):
            return i < j and self.w[i] == x and self._seq_ok(rest, i + 1, j, table)
        return any((x, i, m) in table and self._seq_ok(rest, m, j, table) for m in range(i, j + 1))

    def _fixpoint(self):
        table, changed = set(), True
        while changed:
            changed = False
            for a, rhs in self.g.rules:
                for i in range(self.n + 1):
                    for j in range(i, self.n + 1):
                        if (a, i, j) not in table and self._seq_ok(rhs, i, j, table):
                            table.add((a, i, j))
                            changed = True
        return table

    def accepts(self):
        return (self.g.start, 0, self.n) in self.derivable

    def _ok(self, x, i, j):
        if self.g.is_var(x):
            return (x, i, j) in self.derivable
        return j == i + 1 and self.w[i] == x

    def _splits(self, rhs, i, j):
        """Yield span lists [(x, a, b), ...] covering i..j with every part derivable."""
        if not rhs:
            if i == j:
                yield []
            return
        x, rest = rhs[0], rhs[1:]
        ends = [i + 1] if not self.g.is_var(x) else range(i, j + 1)
        for m in ends:
            if m <= j and self._ok(x, i, m):
                for tail in self._splits(rest, m, j):
                    yield [(x, i, m)] + tail

    def count(self, x=None, i=0, j=None, _active=None):
        """Number of parse trees (math.inf when a derivation cycle is usable)."""
        if x is None:
            x, j = self.g.start, self.n
        if not self._ok(x, i, j):
            return 0
        if not self.g.is_var(x):
            return 1
        key = (x, i, j)
        if key in self._count_memo:
            return self._count_memo[key]
        active = _active if _active is not None else set()
        if key in active:
            return math.inf
        active.add(key)
        total = 0
        for rhs in self.g.by_lhs[x]:
            for parts in self._splits(rhs, i, j):
                prod = 1
                for (y, a, b) in parts:
                    prod *= self.count(y, a, b, active)
                total += prod
        active.discard(key)
        self._count_memo[key] = total
        return total

    def trees(self, limit=2, x=None, i=0, j=None):
        """
        Up to `limit` distinct parse trees as (symbol, children|None). Cycle-free
        trees come first; if the grammar has a usable derivation cycle and fewer
        than `limit` were found, trees that repeat one item on a path are added.
        """
        if x is None:
            x, j = self.g.start, self.n
        found = self._trees(x, i, j, limit, [], 1)[0]
        if found and len(found) < limit and self.count(x, i, j) > len(found):
            pumped = pump_cycle(self.g, found[0])
            extra = [pumped] if pumped else sorted(self._trees(x, i, j, 64, [], 2)[0], key=tree_size)
            for t in extra:
                if t not in found:
                    found.append(t)
                if len(found) >= limit:
                    break
        return found

    def _trees(self, x, i, j, limit, path, max_repeat):
        if not self.g.is_var(x):
            return ([(x, None)] if self._ok(x, i, j) else []), set()
        item = (x, i, j)
        key = (x, i, j, limit)
        if max_repeat == 1 and key in self._trees_memo:
            return self._trees_memo[key], set()
        if path.count(item) >= max_repeat:
            return [], {item}          # cut a derivation cycle; result depends on the ancestor
        if item not in self.derivable:
            return [], set()
        path.append(item)
        found, hits = [], set()
        for rhs in self.g.by_lhs[x]:
            if not rhs:
                if i == j:
                    found.append((x, [(EPS, None)]))
                continue
            for parts in self._splits(rhs, i, j):
                options = []
                for (y, a, b) in parts:
                    lst, h = self._trees(y, a, b, limit, path, max_repeat)
                    hits |= h
                    options.append(lst)
                for combo in itertools.product(*options):
                    found.append((x, list(combo)))
                    if len(found) >= limit:
                        break
                if len(found) >= limit:
                    break
            if len(found) >= limit:
                break
        path.pop()
        hits.discard(item)
        if max_repeat == 1 and not hits:
            self._trees_memo[key] = found[:limit]
        return found[:limit], hits


def epsilon_tree(g, var):
    """A smallest-rank parse tree deriving ε from a nullable variable."""
    rank, order, changed = {}, 0, True
    while changed:
        changed = False
        for a, rhs in g.rules:
            if a not in rank and all(x in rank for x in rhs):
                rank[a] = (order, rhs)
                order += 1
                changed = True

    def build(v):
        rhs = rank[v][1]
        return (v, [build(y) for y in rhs] if rhs else [(EPS, None)])
    return build(var)


def pump_cycle(g, tree):
    """
    Insert one direct cycle X → … X … (other symbols ⇒ ε) at the first node
    where the grammar allows it, giving a second tree with the same yield.
    """
    nullable = g.nullable()

    def walk(node):
        if node[1] is None or not g.is_var(node[0]):
            return None
        for rhs in g.by_lhs[node[0]]:
            for k, y in enumerate(rhs):
                others = rhs[:k] + rhs[k + 1:]
                if y == node[0] and all(z in nullable for z in others):
                    kids = [epsilon_tree(g, z) for z in rhs[:k]] + [node] + [epsilon_tree(g, z) for z in rhs[k + 1:]]
                    return (node[0], kids)
        for idx, child in enumerate(node[1]):
            new = walk(child)
            if new:
                return (node[0], node[1][:idx] + [new] + node[1][idx + 1:])
        return None
    return walk(tree)


def leftmost_derivation(g, tree):
    """List of sentential forms for the leftmost derivation that builds `tree`."""
    form = [tree]
    steps = [Grammar.fmt([n[0] for n in form])]
    while True:
        k = next((i for i, n in enumerate(form) if g.is_var(n[0]) and n[1] is not None), None)
        if k is None:
            break
        kids = [c for c in form[k][1] if c[0] != EPS]
        form = form[:k] + kids + form[k + 1:]
        steps.append(Grammar.fmt([n[0] for n in form]))
    return steps


def tree_size(tree):
    return 1 + sum(tree_size(c) for c in tree[1] or [])


def tree_yield(tree):
    if tree[1] is None:
        return "" if tree[0] == EPS else tree[0]
    return "".join(tree_yield(c) for c in tree[1])


# -----------------------------------------------------------------------------
# Parse-tree rendering (same dark academic style as the automaton renderer)
# -----------------------------------------------------------------------------
def tree_svg(g, tree):
    pos, leaves, max_depth = {}, [0], [0]

    def place(node, depth, path):
        max_depth[0] = max(max_depth[0], depth)
        if node[1] is None:
            x = 40 + leaves[0] * 46
            leaves[0] += 1
        else:
            xs = [place(c, depth + 1, path + (i,)) for i, c in enumerate(node[1])]
            x = (xs[0] + xs[-1]) / 2
        pos[path] = (x, 34 + depth * 62)
        return x

    place(tree, 0, ())
    width = max(200, 40 * 2 + (leaves[0] - 1) * 46)
    height = 34 * 2 + max_depth[0] * 62
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" class="parse-tree">',
             '  <style>.edge{stroke:#8b949e;stroke-width:1.2px}'
             '.v{font:italic 18px "Latin Modern Math","STIX Two Text","Times New Roman",serif;fill:#f0f6fc;text-anchor:middle;dominant-baseline:central}'
             '.t{font:18px "Latin Modern Math","STIX Two Text","Times New Roman",serif;fill:#79c0ff;text-anchor:middle;dominant-baseline:central}'
             '.e{font:italic 18px "STIX Two Text","Times New Roman",serif;fill:#8b949e;text-anchor:middle;dominant-baseline:central}</style>',
             f'  <rect x="0" y="0" width="{width}" height="{height}" fill="#07090e" />']

    def draw(node, path):
        x, y = pos[path]
        if node[1] is not None:
            for i, c in enumerate(node[1]):
                cx, cy = pos[path + (i,)]
                lines.append(f'  <line class="edge" x1="{x:.1f}" y1="{y + 12:.1f}" x2="{cx:.1f}" y2="{cy - 12:.1f}" />')
                draw(c, path + (i,))
        css = "v" if g.is_var(node[0]) else ("e" if node[0] == EPS else "t")
        lines.append(f'  <text class="{css}" x="{x:.1f}" y="{y:.1f}">{html.escape(node[0])}</text>')

    draw(tree, ())
    lines.append("</svg>")
    return "\n".join(lines)


TREE_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
body{{background:#0d1117;color:#c9d1d9;font-family:"STIX Two Text","Times New Roman",serif;padding:24px 16px;margin:0}}
main{{max-width:980px;margin:0 auto;display:flex;flex-direction:column;gap:18px}}
h1{{color:#f0f6fc;font-weight:600;font-size:1.5rem;text-align:center}} h2{{color:#f0f6fc;font-size:1.1rem}}
.card{{background:#161b22;border:1px solid #30363d;border-radius:8px;padding:16px 20px;overflow-x:auto}}
.rules{{font-style:italic;line-height:1.6}} .deriv{{font-family:"Courier New",monospace;font-size:.9rem;line-height:1.7}}
.note{{color:#8b949e;font-size:.95rem}}
</style></head><body><main>
<h1>{title}</h1>
<div class="card"><div class="note">{quad}</div><div class="rules">{rules}</div></div>
<div class="card note">{summary}</div>
{trees}
</main></body></html>
"""


def write_tree_page(g, word, trees, count, out_html=None, out_svg=None):
    blocks = []
    for k, t in enumerate(trees, 1):
        deriv = " ⇒ ".join(html.escape(s) for s in leftmost_derivation(g, t))
        blocks.append(f'<div class="card"><h2>Parse tree {k}</h2><div class="deriv">{deriv}</div>{tree_svg(g, t)}</div>')
    shown = "infinitely many (derivation cycle)" if count == math.inf else str(count)
    summary = (f"Input <b>{html.escape(word or EPS)}</b>: parse trees = {shown}. "
               + ("Two distinct parse trees (equivalently, two leftmost derivations) witness ambiguity." if count != 1 else "Unique parse tree for this string."))
    page = TREE_PAGE.format(title=html.escape(f"Parse trees: {g.title}"), quad=html.escape(g.quadruple()),
                            rules="<br>".join(html.escape(r) for r in g.rules_text()), summary=summary, trees="\n".join(blocks))
    if out_html:
        os.makedirs(os.path.dirname(os.path.abspath(out_html)), exist_ok=True)
        with open(out_html, "w", encoding="utf-8") as f:
            f.write(page)
        print(f"  HTML: {out_html}")
    if out_svg and trees:
        os.makedirs(os.path.dirname(os.path.abspath(out_svg)), exist_ok=True)
        with open(out_svg, "w", encoding="utf-8") as f:
            f.write(tree_svg(g, trees[0]))
        print(f"  SVG:  {out_svg}")


# -----------------------------------------------------------------------------
# Conversions
# -----------------------------------------------------------------------------
def all_words(alphabet, max_len):
    for n in range(max_len + 1):
        for t in itertools.product(sorted(alphabet), repeat=n):
            yield "".join(t)


def labelled_tests(g, max_len, limit=400):
    words = []
    for n in range(max_len + 1):
        layer = ["".join(t) for t in itertools.product(sorted(g.terminals), repeat=n)]
        if len(words) + len(layer) > limit:
            break
        words += layer
    lang = generate(g, max_len)
    return [{"input": w, "expected": w in lang} for w in words]


def to_pda(g, test_len=5):
    """Theorem 1.5.3: P = ({p, q, r}, Σ, V ∪ Σ ∪ {$}, δ, p, {r})."""
    bottom = next(b for b in ("$", "⊥", "#", "Z0") if b not in g.variables and b not in g.terminals)
    expand = [{"read": EPS, "pop": [a], "push": list(rhs) or EPS} for a, rhs in g.rules]
    match = [{"read": t, "pop": [t], "push": EPS} for t in g.terminals]
    qy = 70 + 44 + 17 * len(expand)
    height = qy + 70 + 44 + 17 * len(match)
    nullable = g.nullable()
    spec = {
        "name": f"{g.name}_pda",
        "type": "pda",
        "title": f"PDA from CFG {g.title} (Theorem 1.5.3)",
        "subtitle": "Type-1 push S$, Type-2 expand a variable, Type-3 match a terminal, Type-4 pop $ and accept",
        "acceptance": "final_and_empty",
        "alphabet": list(g.terminals),
        "stack_alphabet": list(dict.fromkeys(g.variables + g.terminals + [bottom])),
        "width": 760,
        "height": height,
        "sample_input": max((tc["input"] for tc in labelled_tests(g, 4) if tc["expected"]), key=len, default=""),
        "states": [
            {"id": "p", "label": "p", "x": 130, "y": qy, "is_start": True},
            {"id": "q", "label": "q", "x": 380, "y": qy},
            {"id": "r", "label": "r", "x": 630, "y": qy, "is_accept": True},
        ],
        "transitions": [
            {"from": "p", "to": "q", "rules": [{"read": EPS, "pop": EPS, "push": [g.start, bottom]}], "label_offset": -16},
            {"from": "q", "to": "q", "loop": "top", "rules": expand},
            {"from": "q", "to": "q", "loop": "bottom", "rules": match},
            {"from": "q", "to": "r", "rules": [{"read": EPS, "pop": [bottom], "push": EPS}], "label_offset": -16},
        ],
        "test_cases": labelled_tests(g, test_len),
    }
    if not nullable:
        # ε-free grammar: every stacked symbol except $ consumes ≥ 1 input symbol,
        # so successful runs never need a stack taller than |w| + 2.
        spec["stack_limit_base"], spec["stack_limit_per_symbol"] = 2, 1
    return spec


def to_nfa(g, test_len=5):
    """Lemma 1.2.3: right-regular grammar -> NFA with one new final state f."""
    for a, rhs in g.rules:
        ok = len(rhs) <= 1 or (len(rhs) == 2 and not g.is_var(rhs[0]) and g.is_var(rhs[1]))
        if not ok:
            raise GrammarError(f"rule {a} -> {g.fmt(rhs)} is not right regular (A → bB or A → b, b ∈ Σ ∪ {{ε}}); "
                               "split longer terminal prefixes with fresh variables first")
    final = next(f for f in ("f", "q_f", "final") if f not in g.variables)
    edges = {}
    for a, rhs in g.rules:
        sym = rhs[0] if rhs and not g.is_var(rhs[0]) else EPS
        target = rhs[-1] if rhs and g.is_var(rhs[-1]) else final
        edges.setdefault((a, target), []).append(sym)
    states = g.variables + [final]
    n = len(states)
    width = max(640, 160 * n)
    spec = {
        "name": f"{g.name}_nfa",
        "type": "epsilon_nfa" if any(EPS in s for s in edges.values()) else "nfa",
        "title": f"NFA from regular grammar {g.title} (Lemma 1.2.3)",
        "subtitle": "Q = V ∪ {f}, s = S, F = {f}; A → σB gives B ∈ δ(A, σ), A → σ gives f ∈ δ(A, σ)",
        "alphabet": list(g.terminals),
        "width": width,
        "height": 340,
        "states": [{"id": v, "label": v, "x": round(110 + i * (width - 220) / max(1, n - 1)), "y": 180,
                    "is_start": v == g.start, "is_accept": v == final} for i, v in enumerate(states)],
        "transitions": [{"from": a, "to": b, "symbols": sorted(set(s)), **({"loop": "top"} if a == b else {})}
                        for (a, b), s in edges.items()],
        "test_cases": labelled_tests(g, test_len),
    }
    order = {v: i for i, v in enumerate(states)}
    for t in spec["transitions"]:
        if t["from"] != t["to"] and order[t["to"]] < order[t["from"]]:
            t["curve"] = 50
        elif t["from"] != t["to"] and order[t["to"]] - order[t["from"]] > 1:
            t["curve"] = -60
    return spec


def from_nfa(spec):
    """Lemma 1.2.2: R = {q → σp : p ∈ δ(q, σ)} ∪ {q → ε : q ∈ F}."""
    states = [s["id"] for s in spec["states"]]
    start = next(s["id"] for s in spec["states"] if s.get("is_start"))
    rules = []
    for t in spec["transitions"]:
        targets = t["to"] if isinstance(t["to"], list) else [t["to"]]
        syms = t["symbols"] if isinstance(t["symbols"], list) else [s.strip() for s in str(t["symbols"]).split(",")]
        for sym in syms:
            for p in targets:
                rules.append((t["from"], ([] if is_epsilon(sym) else [str(sym)]) + [p]))
    rules += [(s["id"], []) for s in spec["states"] if s.get("is_accept")]
    ordered = [start] + [q for q in states if q != start]
    return Grammar(ordered, [str(a) for a in spec["alphabet"]], start, rules, name=f"{spec.get('name', 'nfa')}_grammar")


# -----------------------------------------------------------------------------
# CLI
# -----------------------------------------------------------------------------
def _load(args):
    try:
        return load_grammar(args.grammar, args.text)
    except (OSError, GrammarError, json.JSONDecodeError, KeyError, IndexError) as err:
        print(f"Invalid grammar: {err}", file=sys.stderr)
        sys.exit(2)


def _write_json(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Wrote {path}")


def cmd_check(args):
    g = _load(args)
    print(g.quadruple())
    for line in g.rules_text():
        print("  " + line)
    print(f"Class: {g.classify()}")
    status = 0
    useless_prod = set(g.variables) - g.productive()
    useless_reach = set(g.variables) - g.reachable()
    if useless_prod:
        print(f"Warning: unproductive variables (derive no terminal string): {sorted(useless_prod)}")
    if useless_reach:
        print(f"Warning: unreachable variables: {sorted(useless_reach)}")
    cyc = g.cyclic_variables()
    if cyc:
        print(f"Warning: derivation cycles A ⇒+ A for {sorted(cyc)}; strings derived through them have infinitely many parse trees")
    if g.start not in g.productive():
        print("Note: L(G) = ∅")
    failed = 0
    for tc in g.test_cases:
        if Parser(g, tc["input"]).accepts() != tc["expected"]:
            failed += 1
            print(f"FAIL '{tc['input'] or EPS}': expected {'∈' if tc['expected'] else '∉'} L(G)")
    if g.test_cases:
        print(f"test_cases: {len(g.test_cases) - failed}/{len(g.test_cases)} agree")
        status = 1 if failed else status
    if args.max_len is not None:
        words = sorted(generate(g, args.max_len), key=lambda w: (len(w), w))
        print(f"Strings of length ≤ {args.max_len} ({len(words)}): " + ", ".join(w or EPS for w in words[:60]) + (" …" if len(words) > 60 else ""))
    return status


def cmd_generate(args):
    g = _load(args)
    words = sorted(generate(g, args.max_len), key=lambda w: (len(w), w))
    for w in words:
        print(w or EPS)
    print(f"# {len(words)} strings of length ≤ {args.max_len}", file=sys.stderr)
    return 0


def cmd_derive(args):
    g = _load(args)
    word = "" if is_epsilon(args.input) else args.input
    p = Parser(g, word)
    if not p.accepts():
        print(f"'{word or EPS}' ∉ L(G): no derivation from {g.start}")
        return 1
    count = p.count()
    trees = p.trees(limit=max(1, args.trees))
    shown = "infinitely many (derivation cycle)" if count == math.inf else count
    print(f"'{word or EPS}' ∈ L(G); parse trees: {shown}")
    for k, t in enumerate(trees, 1):
        print(f"Leftmost derivation {k}: " + " ⇒ ".join(leftmost_derivation(g, t)))
    if args.out or args.svg:
        write_tree_page(g, word, trees, count, args.out, args.svg)
    return 0


def cmd_ambiguity(args):
    g = _load(args)
    for w in sorted(generate(g, args.max_len), key=lambda w: (len(w), w)):
        p = Parser(g, w)
        c = p.count()
        if c >= 2:
            trees = p.trees(limit=2)
            print(f"Ambiguous: '{w or EPS}' has {'infinitely many' if c == math.inf else c} parse trees")
            for k, t in enumerate(trees, 1):
                print(f"Leftmost derivation {k}: " + " ⇒ ".join(leftmost_derivation(g, t)))
            if args.out:
                write_tree_page(g, w, trees, c, args.out)
            return 1
    print(f"No ambiguous string of length ≤ {args.max_len}. This is evidence, not a proof of unambiguity.")
    return 0


def cmd_compare(args):
    g = _load(args)
    lang = generate(g, args.max_len)
    if args.spec:
        with open(args.spec, encoding="utf-8") as f:
            machine = json.load(f)
        other, label, sigma = (lambda w: simulate(machine, w)), args.spec, set(g.terminals) | set(machine.get("alphabet", []))
    elif args.grammar2:
        g2 = load_grammar(args.grammar2)
        lang2 = generate(g2, args.max_len)
        other, label, sigma = (lambda w: w in lang2), args.grammar2, set(g.terminals) | set(g2.terminals)
    else:
        pred = eval(f"lambda w: ({args.predicate})", {"__builtins__": __builtins__})  # local, user-authored check
        other, label = pred, f"predicate {args.predicate}"
        sigma = set(g.terminals) | set(args.alphabet or "")
    mismatches, total = [], 0
    for w in all_words(sigma, args.max_len):
        total += 1
        a, b = w in lang, bool(other(w))
        if a != b:
            mismatches.append((w, a, b))
    if not mismatches:
        print(f"L(G) agrees with {label} on all {total} strings over {{{', '.join(sorted(sigma))}}} of length ≤ {args.max_len}.")
        print("Finite agreement is a sanity check, not an equivalence proof.")
        return 0
    print(f"{len(mismatches)} disagreement(s) with {label} (shortest first):")
    for w, a, b in mismatches[:15]:
        print(f"  '{w or EPS}': grammar {'generates' if a else 'does not generate'}, other {'accepts' if b else 'rejects'}")
    return 1


def cmd_to_pda(args):
    spec = to_pda(_load(args), args.test_len)
    _write_json(spec, args.out)
    return 0


def cmd_to_nfa(args):
    try:
        spec = to_nfa(_load(args), args.test_len)
    except GrammarError as err:
        print(f"Cannot convert: {err}", file=sys.stderr)
        return 2
    _write_json(spec, args.out)
    return 0


def cmd_from_nfa(args):
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    if spec.get("type") == "pda":
        print("from-nfa needs a finite automaton spec", file=sys.stderr)
        return 2
    g = from_nfa(spec)
    text = "\n".join(line.replace("→", "->") for line in g.rules_text())
    print(g.quadruple())
    print(text)
    if args.out:
        rules = {v: [list(r) or [EPS] for r in g.by_lhs[v]] for v in g.variables if g.by_lhs[v]}
        _write_json({"name": g.name, "start": g.start, "variables": g.variables, "terminals": g.terminals,
                     "rules": rules}, args.out)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Context-free grammar checks and CFG/PDA/NFA conversions.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def grammar_args(p):
        src = p.add_mutually_exclusive_group(required=True)
        src.add_argument("--grammar", help="grammar file (.cfg/.txt text or .json)")
        src.add_argument("--text", help="inline grammar, rules separated by ';' e.g. \"S -> 0S1 | ε\"")

    p = sub.add_parser("check", help="validate, classify, warn, and run test_cases")
    grammar_args(p)
    p.add_argument("--max-len", type=int, help="also list generated strings up to this length")
    p.set_defaults(fn=cmd_check)

    p = sub.add_parser("generate", help="list L(G) up to --max-len")
    grammar_args(p)
    p.add_argument("--max-len", type=int, default=6)
    p.set_defaults(fn=cmd_generate)

    p = sub.add_parser("derive", help="leftmost derivation(s) and parse tree(s) for one string")
    grammar_args(p)
    p.add_argument("--input", required=True, help="string to derive (use ε or '' for the empty string)")
    p.add_argument("--trees", type=int, default=1, help="how many distinct parse trees to show")
    p.add_argument("--out", help="write an HTML page with derivations and trees")
    p.add_argument("--svg", help="write the first parse tree as SVG")
    p.set_defaults(fn=cmd_derive)

    p = sub.add_parser("ambiguity", help="find a shortest string with two parse trees")
    grammar_args(p)
    p.add_argument("--max-len", type=int, default=6)
    p.add_argument("--out", help="write both parse trees to an HTML page")
    p.set_defaults(fn=cmd_ambiguity)

    p = sub.add_parser("compare", help="compare L(G) with a machine, predicate, or grammar")
    grammar_args(p)
    tgt = p.add_mutually_exclusive_group(required=True)
    tgt.add_argument("--spec", help="DFA/NFA/PDA JSON spec")
    tgt.add_argument("--grammar2", help="second grammar file")
    tgt.add_argument("--predicate", help="Python expression in w, e.g. \"w.count('a') == w.count('b')\"")
    p.add_argument("--alphabet", help="extra alphabet symbols for --predicate (e.g. ab)")
    p.add_argument("--max-len", type=int, default=7)
    p.set_defaults(fn=cmd_compare)

    for name, fn, doc in (("to-pda", cmd_to_pda, "CFG -> PDA spec (Theorem 1.5.3)"),
                          ("to-nfa", cmd_to_nfa, "right-regular grammar -> NFA spec (Lemma 1.2.3)")):
        p = sub.add_parser(name, help=doc)
        grammar_args(p)
        p.add_argument("--out", required=True, help="output machine JSON spec")
        p.add_argument("--test-len", type=int, default=5, help="label all strings up to this length as test_cases")
        p.set_defaults(fn=fn)

    p = sub.add_parser("from-nfa", help="NFA/DFA spec -> right-regular grammar (Lemma 1.2.2)")
    p.add_argument("--spec", required=True)
    p.add_argument("--out", help="optional grammar JSON output")
    p.set_defaults(fn=cmd_from_nfa)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
