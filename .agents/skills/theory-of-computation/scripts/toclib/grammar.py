"""Context-free grammars: model, generation, parsing, parse trees, conversions."""

import itertools
import math
import os
import json

from .machine import EPS, is_eps, tokenize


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
            if len(t) != 1 or is_eps(t):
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
    """Theorem 1.5.3: P = ({p, q, r}, Σ, V ∪ Σ ∪ {$}, δ, p, {r}) as a compact spec dict."""
    bottom = next(b for b in ("$", "⊥", "#", "Z") if b not in g.variables and b not in g.terminals)
    expand = [[EPS, [a], list(rhs) or EPS, "q"] for a, rhs in g.rules]
    match = [[t, [t], EPS, "q"] for t in g.terminals]
    tests = labelled_tests(g, test_len)
    spec = {
        "name": f"{g.name}_pda",
        "type": "pda",
        "title": f"PDA for the grammar {g.name}",
        "language": "\\text{Theorem 1.5.3: } \\mathcal{L}(P) = \\mathcal{L}(G)",
        "acceptance": "final_and_empty",
        "alphabet": list(g.terminals),
        "stack_alphabet": list(dict.fromkeys(g.variables + g.terminals + [bottom])),
        "start": "p",
        "accept": ["r"],
        "delta": {"p": [[EPS, EPS, [g.start, bottom], "q"]], "q": expand + match + [[EPS, [bottom], EPS, "r"]], "r": []},
        "layout": {"p": [0, 0], "q": [220, 0], "r": [440, 0]},
        "loops": {"q": "top"},
        "notes": {"p": "push S$ (Type 1)", "q": "expand the top variable (Type 2) or match a terminal (Type 3)",
                  "r": "popped $ (Type 4): accept"},
        "tests": {"accept": [t["input"] for t in tests if t["expected"]],
                  "reject": [t["input"] for t in tests if not t["expected"]]},
        "sample_input": max((t["input"] for t in labelled_tests(g, 4) if t["expected"]), key=len, default=""),
    }
    if not g.nullable():
        # ε-free grammar: every stacked symbol except $ consumes input, so height ≤ |w| + 2 suffices.
        spec["stack_limit_base"], spec["stack_limit_per_symbol"] = 2, 1
    return spec


def to_nfa(g, test_len=5):
    """Lemma 1.2.3: right-regular grammar -> NFA with one new final state f (compact spec dict)."""
    for a, rhs in g.rules:
        if not (len(rhs) <= 1 or (len(rhs) == 2 and not g.is_var(rhs[0]) and g.is_var(rhs[1]))):
            raise GrammarError(f"rule {a} -> {g.fmt(rhs)} is not right regular (A → bB or A → b, b ∈ Σ ∪ {{ε}}); "
                               "split longer terminal prefixes with fresh variables first")
    final = next(f for f in ("f", "q_f", "final") if f not in g.variables)
    delta = {v: {} for v in g.variables}
    for a, rhs in g.rules:
        sym = rhs[0] if rhs and not g.is_var(rhs[0]) else EPS
        target = rhs[-1] if rhs and g.is_var(rhs[-1]) else final
        delta[a].setdefault(sym, [])
        if target not in delta[a][sym]:
            delta[a][sym].append(target)
    tests = labelled_tests(g, test_len)
    return {
        "name": f"{g.name}_nfa",
        "type": "nfa",
        "title": f"NFA for the right-regular grammar {g.name}",
        "language": "\\text{Lemma 1.2.3: } Q = \\mathcal{V} \\cup \\{f\\},\\ F = \\{f\\}",
        "alphabet": list(g.terminals),
        "states": g.variables + [final],
        "start": g.start,
        "accept": [final],
        "delta": delta,
        "tests": {"accept": [t["input"] for t in tests if t["expected"]],
                  "reject": [t["input"] for t in tests if not t["expected"]]},
    }


def from_fa(m):
    """Lemma 1.2.2: R = {q → σp : p ∈ δ(q, σ)} ∪ {q → ε : q ∈ F} for a DFA/NFA Machine."""
    rules = [(q, ([] if sym == EPS else [sym]) + [t]) for (q, sym), targets in m.delta.items() for t in targets]
    rules += [(q, []) for q in m.states if q in m.accept]
    ordered = [m.start] + [q for q in m.states if q != m.start]
    return Grammar(ordered, list(m.alphabet), m.start, rules, name=f"{m.name}_grammar")
