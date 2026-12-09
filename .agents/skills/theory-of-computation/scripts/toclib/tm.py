"""
Deterministic single-tape Turing machines in the lecture's conventions.

  δ : Q × Γ → Q × Γ × {L, R, S}, blank '#', tape infinite to the right only;
  a left move on the leftmost square leaves the head where it is.

Two modes (Turing-machine notes, §1.1 and §1.2):
  compute  start (q0, #ω#̲)  — head on the blank just after ω; halts in H;
           output y when the halting tape is #y#̲ (Definition 1.1.4).
  decide   start (q0, #̲ω)   — head on the leftmost square; H = {q_acc, q_rej}.
"""

import re

MOVES = ("L", "R", "S")
DEFAULT_STEP_LIMIT = 20000
_RULE = re.compile(r"^\s*(.+?)\s*(?:->|→)\s*(?:(.+?)\s*,\s*)?([LRS])\s*(?:to\s+|/\s*|:\s*)?\s*(\S+)\s*$")


def _symbols(x):
    if isinstance(x, (list, tuple)):
        return [str(s).strip() for s in x]
    s = str(x).strip()
    return [t.strip() for t in s.split(",")] if "," in s and s != "," else [s]


def parse(m, d):
    """Fill the TM-specific fields of Machine `m` from spec dict `d`."""
    p = m.problems
    m.mode = d.get("mode", "decide")
    if m.mode in ("recognize", "accept"):
        m.mode = "decide"
    m.blank = str(d.get("blank", "#"))
    m.step_limit = int(d.get("step_limit", DEFAULT_STEP_LIMIT))
    m.require_total = bool(d.get("require_total", False))
    m.hide_reject = bool(d.get("hide_reject", False))   # diagram only: omit q_rej and the moves into it
    m.start_tape = d.get("start_tape")          # e.g. "##{w}#" (building blocks such as SH_L)
    m.start_head = d.get("start_head")          # int, "first", or "last"
    gamma = d.get("tape_alphabet")
    m.tape_alphabet = (list(gamma) if isinstance(gamma, str) else [str(g) for g in gamma]) if gamma else []
    m.tm = {}
    if m.mode == "decide":
        m.accept_state = str(d.get("accept_state", d.get("accept", "qacc")))
        m.reject_state = str(d.get("reject_state", d.get("reject", "qrej")))
        if isinstance(d.get("accept"), list):
            m.accept_state = str(d["accept"][0])
        m.accept = {m.accept_state}
        m.halting = {m.accept_state, m.reject_state}
    else:
        h = d.get("halt", ["h"])
        m.halting = {str(x) for x in (h if isinstance(h, list) else [h])}
        m.accept = set(m.halting)
    for src, row in d.get("delta", {}).items():
        if src not in m.states:
            m.states.append(src)
        for raw in row:
            rule = _rule(raw, p)
            if not rule:
                continue
            reads, write, move, to = rule
            if to not in m.states:
                m.states.append(to)
            for r in reads:
                new = (write if write is not None else r, move, to)
                old = m.tm.get((src, r))
                if old and old != new:
                    p.append(f"TM not deterministic: δ({src}, {r}) has two different moves {old} and {new}")
                m.tm[(src, r)] = new
    for q in sorted(m.halting):          # halting states last, so Q reads q0, q1, …, then H
        if q in m.states:
            m.states.remove(q)
        m.states.append(q)
    if not m.tape_alphabet:
        seen = list(m.alphabet) + [m.blank]
        for (q, r), (w, _, _) in m.tm.items():
            seen += [r, w]
        m.tape_alphabet = list(dict.fromkeys(seen))

    tests = d.get("tests", {})
    m.loop_tests, m.output_tests, m.config_tests = [], {}, {}
    if isinstance(tests, dict):
        m.config_tests = {("" if k == "ε" else k): v for k, v in tests.get("configs", {}).items()}
        m.loop_tests = ["" if x in ("ε", "") else str(x) for x in tests.get("loop", [])]
        m.output_tests = {("" if k in ("ε",) else k): ("" if v in ("ε",) else v) for k, v in tests.get("outputs", {}).items()}


def _rule(raw, problems):
    """[reads, write, move, target] | 'a,b -> R q1' | 'a -> $,R q2' | {read, write, move, to}."""
    if isinstance(raw, str):
        mt = _RULE.match(raw)
        if not mt:
            problems.append(f"cannot parse TM rule '{raw}' (use [read, write, move, target], write '' = keep)")
            return None
        reads, write, move, to = mt.groups()
    elif isinstance(raw, dict):
        reads, write, move, to = raw.get("read"), raw.get("write"), raw.get("move"), raw.get("to")
    elif isinstance(raw, (list, tuple)) and len(raw) == 4:
        reads, write, move, to = raw
    else:
        problems.append(f"TM rule {raw} must be [read, write, move, target]")
        return None
    move = str(move).strip().upper()
    if move not in MOVES:
        problems.append(f"TM rule {raw}: move must be L, R or S")
        return None
    write = None if write in (None, "", "-", "same") else str(write).strip()
    return _symbols(reads), write, move, str(to)


def validate(m):
    errs, warns = [], []
    gamma, sigma = set(m.tape_alphabet), set(m.alphabet)
    if m.blank in sigma:
        errs.append(f"the blank '{m.blank}' must not be an input symbol (Σ ⊆ Γ ∖ {{#}})")
    if not sigma <= gamma:
        errs.append(f"input symbols {sorted(sigma - gamma)} missing from the tape alphabet Γ")
    if m.blank not in gamma:
        errs.append(f"the blank '{m.blank}' must be in the tape alphabet Γ")
    if m.mode == "decide":
        if m.accept_state == m.reject_state:
            errs.append("q_acc and q_rej must be different states")
    elif not m.halting:
        errs.append("a computing TM needs at least one halting state ('halt')")
    if m.mode not in ("decide", "compute"):
        errs.append("mode must be 'decide' or 'compute'")
    for (q, r), (w, mv, to) in m.tm.items():
        if q in m.halting:
            errs.append(f"halting state {q} has an outgoing move on '{r}' (halting states do not operate)")
        if r not in gamma or w not in gamma:
            errs.append(f"δ({q}, {r}) reads or writes a symbol outside Γ = {sorted(gamma)}")
    missing = [(q, a) for q in m.states if q not in m.halting for a in m.tape_alphabet if (q, a) not in m.tm]
    if missing:
        msg = (f"δ is not total: {len(missing)} undefined pair(s), e.g. " +
               ", ".join(f"δ({q}, {a})" for q, a in missing[:6]) +
               (" — fine if they can never be reached (e.g. q0 only ever reads the first blank); a run that reaches one"
                + (" is reported as an implicit reject" if m.mode == "decide" else " crashes")))
        (errs if m.require_total else warns).append(msg)
    if getattr(m, "start_tape", None) and "{w}" not in m.start_tape:
        errs.append("start_tape must contain {w} where the input goes")
    # building blocks with a custom start tape may receive several blank-separated words
    allowed = sigma | ({m.blank} if getattr(m, "start_tape", None) else set())
    for w in list(m.output_tests) + m.loop_tests + list(getattr(m, "config_tests", {})):
        bad = sorted(set(w) - allowed)
        if bad:
            errs.append(f"test '{w}' uses symbols outside Σ: {bad}")
    m.warnings = warns
    return errs


# -----------------------------------------------------------------------------
# Simulation
# -----------------------------------------------------------------------------
def start_config(m, word):
    if getattr(m, "start_tape", None):
        tape = list(m.start_tape.replace("{w}", word))
        h = m.start_head
        head = len(tape) - 1 if h in (None, "last") else 0 if h == "first" else int(h)
        return m.start, tape, head
    tape = [m.blank] + list(word)
    if m.mode == "compute":
        tape.append(m.blank)
        return m.start, tape, len(word) + 1
    return m.start, tape, 0


def step(m, state, tape, head):
    """One move. Returns (state, tape, head) or None when δ is undefined (stuck)."""
    if head >= len(tape):
        tape = tape + [m.blank] * (head - len(tape) + 1)
    rule = m.tm.get((state, tape[head]))
    if rule is None:
        return None
    w, mv, to = rule
    tape = tape[:head] + [w] + tape[head + 1:]
    head = max(0, head - 1) if mv == "L" else head + 1 if mv == "R" else head
    if head >= len(tape):
        tape = tape + [m.blank]
    return to, tape, head


def _key(m, state, tape, head):
    t = "".join(tape).rstrip(m.blank)
    return state, head, t


def run(m, word, limit=None, keep=True):
    """
    {'status': accept|reject|halt|stuck|loop|limit, 'configs': [(state, tape, head)], 'steps', 'output'}.
    'loop' = an exact configuration repeated (provably runs forever); 'limit' = step limit reached.
    """
    limit = limit or m.step_limit
    state, tape, head = start_config(m, word)
    configs = [(state, tape, head)]
    seen = {_key(m, state, tape, head)}
    status, steps = None, 0
    while status is None:
        if state in m.halting:
            status = ("accept" if state == m.accept_state else "reject") if m.mode == "decide" else "halt"
            break
        if steps >= limit:
            status = "limit"
            break
        nxt = step(m, state, tape, head)
        if nxt is None:
            status = "stuck"
            break
        state, tape, head = nxt
        steps += 1
        if keep:
            configs.append((state, tape, head))
        k = _key(m, state, tape, head)
        if k in seen and state not in m.halting:
            status = "loop"
            break
        seen.add(k)
    if not keep:
        configs.append((state, tape, head))
    return {"status": status, "configs": configs, "steps": steps, "output": output_of(m, tape, head) if status == "halt" else None}


def output_of(m, tape, head):
    """y when the tape reads #y#̲ (head on the blank right after y), else None."""
    if head < 1:                         # #y#̲ needs the leading blank to the left of the head
        return None
    t = list(tape) + [m.blank] * (head + 2 - len(tape))
    if t[0] != m.blank or t[head] != m.blank or any(c != m.blank for c in t[head:]):
        return None
    y = t[1:head]
    return None if m.blank in y else "".join(y)


def accepts(m, word):
    return run(m, word, keep=False)["status"] == "accept"


def failing(m):
    """Tests that disagree: [(word, expected, got)]."""
    bad = []
    for w, exp in m.tests:
        st = run(m, w, keep=False)["status"]
        got = st == "accept"
        if m.mode == "decide" and got != exp:
            bad.append((w, "accept" if exp else "reject", st))
        elif m.mode == "decide" and not exp and st in ("loop", "limit"):
            bad.append((w, "reject (halting)", st))
    for w in m.loop_tests:
        st = run(m, w, keep=False)["status"]
        if st not in ("loop", "limit"):
            bad.append((w, "loop forever", st))
    for w, cfg in getattr(m, "config_tests", {}).items():
        r = run(m, w, keep=False)
        got = config_text(m, *r["configs"][-1]).split(", ", 1)[1][:-1]
        if r["status"] not in ("halt", "accept", "reject") or got != cfg:
            bad.append((w, f"halting tape {cfg}", f"{r['status']} with tape {got}"))
    for w, y in m.output_tests.items():
        r = run(m, w, keep=False)
        if r["status"] != "halt" or r["output"] != y:
            bad.append((w, f"output '{y or 'ε'}'", f"{r['status']}" + (f" with output '{r['output']}'" if r["output"] is not None else "")))
    return bad


# -----------------------------------------------------------------------------
# Formatting (lecture style: trailing blanks omitted, head symbol underlined)
# -----------------------------------------------------------------------------
def _visible(m, tape, head):
    t = list(tape)
    last = max([i for i, c in enumerate(t) if c != m.blank] + [0])
    end = max(last, head)
    return t[: end + 1] + [m.blank] * (end + 1 - len(t))


def config_text(m, state, tape, head):
    cells = _visible(m, tape, head)
    return f"({m.label(state)}, " + "".join(f"[{c}]" if i == head else c for i, c in enumerate(cells)) + ")"


def config_tex(m, state, tape, head):
    from .machine import word_tex
    cells = _visible(m, tape, head)
    left, mid, right = "".join(cells[:head]), cells[head], "".join(cells[head + 1:])
    parts = ([word_tex(left)] if left else []) + [r"\underline{" + word_tex(mid) + "}"] + ([word_tex(right)] if right else [])
    return f"({m.tex(state)},\\ " + "".join(parts) + ")"


def move_text(m, q, r):
    w, mv, to = m.tm[(q, r)]
    return f"{r} → {mv}" if w == r else f"{r} → {w},{mv}"


def edge_lines(m):
    """Group δ by edge and by effect, lecture notation: 'a,b → R', 'a → $,R'."""
    order = {g: i for i, g in enumerate(m.tape_alphabet)}
    groups = {}
    for (q, r), (w, mv, to) in m.tm.items():
        eff = (None if w == r else w, mv)
        groups.setdefault((q, to), {}).setdefault(eff, []).append(r)
    out = []
    for (q, to), effs in groups.items():
        lines = []
        for (w, mv), reads in sorted(effs.items(), key=lambda kv: min(order.get(r, 99) for r in kv[1])):
            rs = ",".join(sorted(reads, key=lambda r: order.get(r, 99)))
            lines.append(f"{rs} → {mv}" if w is None else f"{rs} → {w},{mv}")
        out.append((q, to, lines))
    return out


def js_data(m):
    return {"tm": {f"{q}\u0001{r}": list(v) for (q, r), v in m.tm.items()}, "blank": m.blank, "mode": m.mode,
            "start_tape": getattr(m, "start_tape", None), "start_head": getattr(m, "start_head", None),
            "halting": sorted(m.halting), "accept_state": getattr(m, "accept_state", None),
            "step_limit": m.step_limit}
