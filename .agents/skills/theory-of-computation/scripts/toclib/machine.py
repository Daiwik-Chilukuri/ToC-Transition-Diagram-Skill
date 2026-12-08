"""Machine model: load a spec (compact or verbose JSON), normalize, validate."""

import json
import re

EPS = "ε"
EPSILON_SPELLINGS = {"\\epsilon", "epsilon", "eps", "\\varepsilon", "varepsilon", "ε", "ϵ", "λ", ""}
TYPE_ALIASES = {
    "dfa": "dfa", "product_dfa": "dfa", "nfa": "nfa", "epsilon_nfa": "nfa", "enfa": "nfa", "ε-nfa": "nfa", "pda": "pda",
    "tm": "tm", "turing": "tm",
}
PDA_ACCEPTANCE = ("final_and_empty", "final_state", "empty_stack")


class SpecError(ValueError):
    pass


def is_eps(sym):
    return sym is None or str(sym).strip() in EPSILON_SPELLINGS


def norm_sym(sym):
    return EPS if is_eps(sym) else str(sym).strip()


def split_symbols(symbols):
    """'0, 1' / ['0','1'] / '0' -> ['0', '1'] with every epsilon spelling mapped to 'ε'."""
    if isinstance(symbols, str):
        parts = [s for s in symbols.split(",")] if "," in symbols else [symbols]
    elif isinstance(symbols, (list, tuple)):
        parts = list(symbols)
    else:
        parts = [symbols]
    return [norm_sym(s) for s in parts if str(s).strip() or len(parts) == 1]


def tokenize(text, vocabulary=()):
    """Split into symbols, longest match against multi-character names first; ε = empty."""
    if isinstance(text, (list, tuple)):
        return [str(t) for t in text if not is_eps(t)]
    if is_eps(text):
        return []
    vocab = sorted((v for v in vocabulary if len(v) > 1), key=len, reverse=True)
    out, i, s = [], 0, str(text)
    while i < len(s):
        if s[i].isspace():
            i += 1
            continue
        for v in vocab:
            if s.startswith(v, i):
                out.append(v)
                i += len(v)
                break
        else:
            if s[i] not in "εϵ":
                out.append(s[i])
            i += 1
    return out


def stack_word(tokens):
    if not tokens:
        return EPS
    return ("" if all(len(t) == 1 for t in tokens) else " ").join(tokens)


# -----------------------------------------------------------------------------
# Labels: plain text and TeX
# -----------------------------------------------------------------------------
def label_segments(label):
    """
    Split a display label into (text, role) pieces, role in {'id', 'sub', 'plain'}.
    'q0' -> [('q','id'), ('0','sub')]; '(p0, q1)' keeps punctuation plain;
    'q_trap' -> [('q','id'), ('trap','sub')]; '0%3' stays plain.
    """
    s, out, i = str(label), [], 0
    while i < len(s):
        m = re.match(r"([A-Za-z]+)(?:_([A-Za-z0-9]+)|(\d+))?", s[i:])
        if m and (i == 0 or not s[i - 1].isdigit()):
            out.append((m.group(1), "id"))
            sub = m.group(2) or m.group(3)
            if sub:
                out.append((sub, "sub"))
            i += m.end()
        else:
            out.append((s[i], "plain"))
            i += 1
    return out


def label_tex(label):
    """TeX for a state label: q0 -> q_{0}, {q0, q1} -> \\{q_{0}, q_{1}\\}, ∅ -> \\emptyset."""
    if label in ("∅", "{}"):
        return r"\emptyset"
    parts = []
    for text, role in label_segments(label):
        if role == "id":
            parts.append(text if len(text) == 1 else r"\mathit{" + text + "}")
        elif role == "sub":
            parts.append("_{" + (text if text.isdigit() or len(text) == 1 else r"\text{" + text + "}") + "}")
        else:
            parts.append({"{": r"\{", "}": r"\}", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
                          "∅": r"\emptyset", " ": r"\,", "ε": r"\varepsilon"}.get(text, text))
    return "".join(parts)


def word_tex(word):
    """TeX for an input or stack string."""
    if not word or word == EPS:
        return r"\varepsilon"
    esc = {"$": r"\$", "#": r"\#", "%": r"\%", "{": r"\{", "}": r"\}", "_": r"\_", "&": r"\&", "ε": r"\varepsilon",
           "⊥": r"\bot"}
    return r"\mathtt{" + "".join(esc.get(c, c) for c in word) + "}"


# -----------------------------------------------------------------------------
# Model
# -----------------------------------------------------------------------------
class Machine:
    """Normalized DFA / NFA / PDA / Turing machine."""

    def __init__(self):
        self.name = "machine"
        self.type = "dfa"          # spec type as written (dfa, product_dfa, nfa, epsilon_nfa, pda)
        self.kind = "dfa"          # dfa | nfa | pda
        self.title = ""
        self.language = ""         # TeX
        self.description = ""
        self.alphabet = []
        self.states = []
        self.labels = {}
        self.notes = {}
        self.start = None
        self.accept = set()
        self.delta = {}            # FA: (state, symbol|ε) -> [targets]
        self.rules = []            # PDA: dicts from,to,read('' = ε),pop[],push[]
        self.stack_alphabet = []
        self.acceptance = "final_and_empty"
        self.stack_limit = None
        self.stack_limit_base = 16
        self.stack_limit_per_symbol = 2
        self.pos = {}
        self.edge_style = {}       # (from, to) -> {curve, label_offset, loop}
        self.tests = []            # [(word, expected)]
        self.sample_input = None
        self.size = None           # optional (width, height)
        self.problems = []         # load-time problems reported by validate()
        self.warnings = []         # non-fatal findings (e.g. partial TM δ)
        # Turing machines (see tm.py)
        self.mode = "decide"
        self.blank = "#"
        self.tape_alphabet = []
        self.tm = {}
        self.halting = set()
        self.loop_tests = []
        self.output_tests = {}

    @property
    def has_epsilon(self):
        return any(sym == EPS for (_, sym) in self.delta) if self.kind != "pda" else True

    @property
    def kind_name(self):
        if self.kind == "pda":
            return "Pushdown automaton"
        if self.kind == "tm":
            return "Turing machine (decider)" if self.mode == "decide" else "Turing machine (computing a function)"
        if self.kind == "dfa":
            return "Product DFA" if self.type == "product_dfa" else "Deterministic finite automaton"
        return "ε-NFA" if self.has_epsilon else "Nondeterministic finite automaton"

    def label(self, q):
        return self.labels.get(q, q)

    def tex(self, q):
        return label_tex(self.label(q))

    def edges(self):
        """Group transitions by (from, to) for drawing: [(from, to, [label lines])]."""
        groups = {}
        if self.kind == "tm":
            from .tm import edge_lines
            return edge_lines(self)
        if self.kind == "pda":
            for r in self.rules:
                groups.setdefault((r["from"], r["to"]), []).append(rule_text(r))
        else:
            order = {a: i for i, a in enumerate(self.alphabet + [EPS])}
            for (q, sym), targets in self.delta.items():
                for t in targets:
                    groups.setdefault((q, t), []).append(sym)
            for k in groups:
                groups[k] = [", ".join(sorted(set(groups[k]), key=lambda s: order.get(s, 99)))]
        return [(a, b, lines) for (a, b), lines in groups.items()]


def rule_text(r):
    return f"{r['read'] or EPS}, {stack_word(r['pop'])} → {stack_word(r['push'])}"


def rule_tex(r):
    read = word_tex(r["read"]) if r["read"] else r"\varepsilon"
    return read + r",\ " + word_tex(stack_word(r["pop"])) + r" \to " + word_tex(stack_word(r["push"]))


# -----------------------------------------------------------------------------
# Loading
# -----------------------------------------------------------------------------
_RULE_STR = re.compile(r"^\s*(.+?)\s*,\s*(.+?)\s*(?:->|→)\s*(.+?)\s+(?:to\s+|/\s*|:\s*)?(\S+)\s*$")


def _pda_rule(raw, src, gamma, problems):
    """['read','pop','push','target'] | 'read, pop -> push target' | {read,pop,push,to}."""
    if isinstance(raw, str):
        m = _RULE_STR.match(raw)
        if not m:
            problems.append(f"cannot parse PDA rule '{raw}' (use [read, pop, push, target])")
            return None
        raw = list(m.groups())
    if isinstance(raw, (list, tuple)):
        if len(raw) != 4:
            problems.append(f"PDA rule {raw} must be [read, pop, push, target]")
            return None
        read, pop, push, to = raw
    else:
        read, pop, push, to = raw.get("read", EPS), raw.get("pop", EPS), raw.get("push", EPS), raw.get("to")
    read = "" if is_eps(read) else str(read).strip()
    return {"from": src, "to": to, "read": read, "pop": tokenize(pop, gamma), "push": tokenize(push, gamma)}


def from_dict(d, name=None):
    if not isinstance(d, dict):
        raise SpecError("spec must be a JSON object")
    m = Machine()
    p = m.problems
    m.name = d.get("name") or name or "machine"
    m.type = str(d.get("type", "dfa")).lower()
    if m.type not in TYPE_ALIASES:
        raise SpecError(f"unknown type '{m.type}'; use dfa, nfa, pda, or tm")
    m.kind = TYPE_ALIASES[m.type]
    m.title = d.get("title", "")
    m.language = d.get("language", "")          # TeX
    m.description = d.get("subtitle", "")        # plain prose (legacy specs)
    m.description = d.get("description", m.description)
    alpha = d.get("alphabet", [])
    m.alphabet = list(alpha) if isinstance(alpha, str) and "," not in alpha else split_symbols(alpha)
    m.alphabet = [str(a) for a in m.alphabet]
    m.stack_alphabet = [str(g) for g in (list(d["stack_alphabet"]) if isinstance(d.get("stack_alphabet"), str)
                                         else d.get("stack_alphabet", []))]
    m.acceptance = d.get("acceptance", "final_and_empty")
    m.stack_limit = d.get("stack_limit")
    m.stack_limit_base = d.get("stack_limit_base", 16)
    m.stack_limit_per_symbol = d.get("stack_limit_per_symbol", 2)
    m.sample_input = d.get("sample_input")
    if "width" in d and "height" in d:
        m.size = (d["width"], d["height"])

    # --- states -------------------------------------------------------------
    starts = []
    for s in d.get("states", []):
        if isinstance(s, dict):
            sid = s.get("id")
            if not isinstance(sid, str) or not sid:
                p.append("every state object needs a string 'id'")
                continue
            if sid in m.states:
                p.append(f"duplicate state id '{sid}'")
            m.states.append(sid)
            if "label" in s and s["label"] != sid:
                m.labels[sid] = s["label"]
            if s.get("is_start"):
                starts.append(sid)
            if s.get("is_accept"):
                m.accept.add(sid)
            if "x" in s and "y" in s:
                m.pos[sid] = (s["x"], s["y"])
            if s.get("note"):
                m.notes[sid] = s["note"]
        else:
            if str(s) in m.states:
                p.append(f"duplicate state id '{s}'")
            m.states.append(str(s))
    if "start" in d:
        starts.append(str(d["start"]))
    starts = list(dict.fromkeys(starts))
    if len(starts) != 1:
        p.append(f"exactly one start state is required (found {len(starts)}: {starts})")
    m.start = starts[0] if starts else (m.states[0] if m.states else None)
    if m.kind != "tm":
        for q in d.get("accept", []):
            m.accept.add(str(q))
    m.labels.update({str(k): str(v) for k, v in d.get("labels", {}).items()})
    m.notes.update({str(k): str(v) for k, v in d.get("notes", {}).items()})
    for k, v in d.get("layout", {}).items():
        m.pos[str(k)] = tuple(v)

    def add_state(q):
        if q is not None and q not in m.states:
            m.states.append(q)

    # --- transitions --------------------------------------------------------
    if m.kind == "tm":
        from .tm import parse
        add_state(m.start)
        parse(m, d)
    elif "delta" in d:
        add_state(m.start)
        for src, row in d["delta"].items():
            add_state(src)
            if m.kind == "pda":
                for raw in row:
                    r = _pda_rule(raw, src, m.stack_alphabet, p)
                    if r:
                        m.rules.append(r)
                        add_state(r["to"])
            else:
                if not isinstance(row, dict):
                    p.append(f"delta['{src}'] must map symbols to targets")
                    continue
                for syms, targets in row.items():
                    tl = targets if isinstance(targets, list) else [targets]
                    for sym in split_symbols(syms):
                        bucket = m.delta.setdefault((src, sym), [])
                        for t in tl:
                            t = str(t)
                            add_state(t)
                            if t not in bucket:
                                bucket.append(t)
    for t in d.get("transitions", []):
        if not isinstance(t, dict):
            p.append("every transition must be an object")
            continue
        src, dst = t.get("from"), t.get("to")
        style = {k: t[k] for k in ("curve", "label_offset", "loop") if k in t}
        if m.kind == "pda":
            for raw in t.get("rules", []):
                rr = dict(raw) if isinstance(raw, dict) else raw
                if isinstance(rr, dict):
                    rr["to"] = dst
                r = _pda_rule(rr, src, m.stack_alphabet, p)
                if r:
                    m.rules.append(r)
            if not t.get("rules"):
                p.append(f"PDA edge {src}→{dst} needs a non-empty 'rules' list")
        else:
            dsts = dst if isinstance(dst, list) else [dst]
            syms = split_symbols(t.get("symbols", []))
            if not syms:
                p.append(f"edge {src}→{dst} has no symbols")
            for sym in syms:
                bucket = m.delta.setdefault((src, sym), [])
                for x in dsts:
                    if x not in bucket:
                        bucket.append(x)
        for x in (dst if isinstance(dst, list) else [dst]):
            if style:
                m.edge_style[(src, x)] = style
    for key, style in d.get("edges", {}).items():
        a, _, b = key.partition("->")
        m.edge_style[(a.strip(), b.strip())] = style
    for q, side in d.get("loops", {}).items():
        m.edge_style.setdefault((q, q), {})["loop"] = side

    # --- tests --------------------------------------------------------------
    tests = d.get("tests", d.get("test_cases", []))
    if isinstance(tests, dict):
        m.tests = [(norm_word(w), True) for w in tests.get("accept", [])] + \
                  [(norm_word(w), False) for w in tests.get("reject", [])]
    else:
        for tc in tests:
            if not isinstance(tc, dict) or not isinstance(tc.get("input"), str) or not isinstance(tc.get("expected"), bool):
                p.append("each test case needs a string 'input' and boolean 'expected'")
                continue
            m.tests.append((norm_word(tc["input"]), tc["expected"]))
    return m


def norm_word(w):
    return "" if is_eps(w) else str(w)


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise SpecError(f"{path}: invalid JSON ({e})")
    import os
    return from_dict(data, os.path.splitext(os.path.basename(path))[0])


# -----------------------------------------------------------------------------
# Validation
# -----------------------------------------------------------------------------
def validate(m):
    """List of problems; empty means well formed (DFAs total and deterministic)."""
    errs = list(m.problems)
    states = set(m.states)
    if not m.states:
        errs.append("no states")
    if not m.alphabet:
        errs.append("missing alphabet")
    for a in m.alphabet:
        if is_eps(a):
            errs.append("ε is the empty string, not an alphabet symbol; remove it from the alphabet")
        elif len(a) != 1:
            errs.append(f"alphabet symbol '{a}' must be one character")
    sigma = set(m.alphabet)
    for q in m.accept:
        if q not in states:
            errs.append(f"accept state '{q}' is not a state")
    if m.start not in states:
        errs.append(f"start state '{m.start}' is not a state")

    if m.kind == "tm":
        from .tm import validate as validate_tm
        errs += validate_tm(m)
    elif m.kind == "pda":
        if not m.stack_alphabet:
            errs.append("a PDA needs a stack_alphabet")
        if m.acceptance not in PDA_ACCEPTANCE:
            errs.append(f"acceptance must be one of {', '.join(PDA_ACCEPTANCE)}")
        gamma = set(m.stack_alphabet)
        for r in m.rules:
            where = f"rule {r['from']} → {r['to']} ({rule_text(r)})"
            if r["from"] not in states or r["to"] not in states:
                errs.append(f"{where}: unknown state")
            if r["read"] and r["read"] not in sigma:
                errs.append(f"{where}: reads '{r['read']}' outside the alphabet")
            bad = [g for g in r["pop"] + r["push"] if g not in gamma]
            if bad:
                errs.append(f"{where}: stack symbols {bad} not in stack_alphabet")
        for key in ("stack_limit", "stack_limit_base", "stack_limit_per_symbol"):
            v = getattr(m, key)
            if v is not None and (not isinstance(v, int) or v < 0):
                errs.append(f"{key} must be a non-negative integer")
    else:
        for (q, sym), targets in m.delta.items():
            if q not in states:
                errs.append(f"δ({q}, {sym}): unknown state '{q}'")
            for t in targets:
                if t not in states:
                    errs.append(f"δ({q}, {sym}): unknown target '{t}'")
            if sym != EPS and sym not in sigma:
                errs.append(f"δ({q}, {sym}): '{sym}' is not in the alphabet {sorted(sigma)}")
        if m.kind == "dfa":
            for (q, sym) in m.delta:
                if sym == EPS:
                    errs.append(f"a DFA cannot have ε-transitions (δ({q}, ε)); use type 'nfa'")
            for q in m.states:
                for a in m.alphabet:
                    t = m.delta.get((q, a), [])
                    if not t:
                        errs.append(f"DFA not total: δ({q}, {a}) undefined — route it to a rejecting trap state")
                    elif len(t) > 1:
                        errs.append(f"DFA not deterministic: δ({q}, {a}) = {t}")
    for w, _ in m.tests:
        bad = sorted(set(w) - sigma)
        if bad:
            errs.append(f"test '{w}' uses symbols outside the alphabet: {bad}")
    return list(dict.fromkeys(errs))
