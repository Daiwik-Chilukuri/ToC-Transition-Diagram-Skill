"""Reference simulators and configuration traces (plain text and TeX)."""

from .machine import EPS, stack_word, word_tex

PDA_MAX_CONFIGS = 20000


# -----------------------------------------------------------------------------
# Finite automata
# -----------------------------------------------------------------------------
def closure(m, states):
    out, todo = set(states), list(states)
    while todo:
        for nxt in m.delta.get((todo.pop(), EPS), []):
            if nxt not in out:
                out.add(nxt)
                todo.append(nxt)
    return out


def fa_frames(m, word):
    """Active sets after 0, 1, ... symbols (stops early when the set becomes empty)."""
    active = closure(m, [m.start])
    frames = [active]
    for sym in word:
        active = closure(m, {t for q in active for t in m.delta.get((q, sym), [])})
        frames.append(active)
        if not active:
            break
    return frames


def fa_accepts(m, word):
    frames = fa_frames(m, word)
    return len(frames) == len(word) + 1 and bool(frames[-1] & m.accept)


# -----------------------------------------------------------------------------
# Pushdown automata: breadth-first search over configurations
# -----------------------------------------------------------------------------
def pda_search(m, word):
    """
    Returns {'accepted', 'witness': [(state, unread, stack)], 'truncated', 'explored'}.
    Stacks are bounded by stack_limit or base + per_symbol·|w| (default 16 + 2|w|),
    and at most PDA_MAX_CONFIGS configurations are kept; 'truncated' means a bound
    cut the search, so a rejection holds only within it.
    """
    limit = m.stack_limit or (m.stack_limit_base + m.stack_limit_per_symbol * len(word))
    nodes = [(m.start, 0, (), -1)]
    truncated = False
    by_state = {}
    for r in m.rules:
        by_state.setdefault(r["from"], []).append(r)

    def moves(idx, reading):
        nonlocal truncated
        q, pos, stack, _ = nodes[idx]
        for r in by_state.get(q, ()):
            if bool(r["read"]) != reading:
                continue
            if reading and (pos >= len(word) or word[pos] != r["read"]):
                continue
            k = len(r["pop"])
            if tuple(stack[:k]) != tuple(r["pop"]):
                continue
            new = tuple(r["push"]) + stack[k:]
            if len(new) > limit:
                truncated = True
                continue
            yield (r["to"], pos + reading, new, idx)

    def close(ids):
        nonlocal truncated
        seen = {nodes[i][:3] for i in ids}
        out, todo = list(ids), list(ids)
        while todo:
            for node in moves(todo.pop(), False):
                if node[:3] in seen:
                    continue
                if len(nodes) >= PDA_MAX_CONFIGS:
                    truncated = True
                    return out
                seen.add(node[:3])
                nodes.append(node)
                out.append(len(nodes) - 1)
                todo.append(len(nodes) - 1)
        return out

    frontier = close([0])
    for _ in word:
        nxt, seen = [], set()
        for i in frontier:
            for node in moves(i, True):
                if node[:3] not in seen:
                    seen.add(node[:3])
                    nodes.append(node)
                    nxt.append(len(nodes) - 1)
        frontier = close(nxt)
        if not frontier:
            break

    def ok(i):
        q, pos, stack, _ = nodes[i]
        if pos != len(word):
            return False
        if m.acceptance == "final_state":
            return q in m.accept
        if m.acceptance == "empty_stack":
            return not stack
        return q in m.accept and not stack

    hit = next((i for i in frontier if ok(i)), None)
    witness = []
    while hit is not None and hit >= 0:
        q, pos, stack, parent = nodes[hit]
        witness.append((q, word[pos:], list(stack)))
        hit = parent
    return {"accepted": bool(witness), "witness": witness[::-1], "truncated": truncated, "explored": len(nodes)}


def accepts(m, word):
    return pda_search(m, word)["accepted"] if m.kind == "pda" else fa_accepts(m, word)


def failing_tests(m):
    return [(w, e) for w, e in m.tests if accepts(m, w) != e]


# -----------------------------------------------------------------------------
# Traces
# -----------------------------------------------------------------------------
def _set_tex(m, states):
    if not states:
        return r"\emptyset"
    ordered = [q for q in m.states if q in states]
    if m.kind == "dfa" and len(ordered) == 1:
        return m.tex(ordered[0])
    return r"\{" + ", ".join(m.tex(q) for q in ordered) + r"\}"


def _set_text(m, states):
    ordered = [m.label(q) for q in m.states if q in states]
    if m.kind == "dfa" and len(ordered) == 1:
        return ordered[0]
    return "{" + ", ".join(ordered) + "}" if ordered else "∅"


def trace(m, word):
    """
    {'accepted', 'tex', 'text', 'note'}: the DFA run, the NFA active-set run
    (ε-closures applied), or one accepting PDA computation.
    """
    if m.kind == "pda":
        res = pda_search(m, word)
        if res["accepted"]:
            tex = r" \vdash ".join(f"({m.tex(q)},\\ {word_tex(x)},\\ {word_tex(stack_word(s))})" for q, x, s in res["witness"])
            text = " ⊢ ".join(f"({m.label(q)}, {x or EPS}, {stack_word(s)})" for q, x, s in res["witness"])
            last = res["witness"][-1][0]
            note = f"accepted: {m.label(last)} ∈ F" + (" with empty stack" if m.acceptance == "final_and_empty" else "")
        else:
            tex = text = ""
            note = (f"rejected: none of the {res['explored']} reachable configurations is accepting"
                    + (" (search bounded; rejection holds within the bound)" if res["truncated"] else ""))
        return {"accepted": res["accepted"], "tex": tex, "text": text, "note": note}

    frames = fa_frames(m, word)
    tex_parts, text_parts = [], []
    for i, f in enumerate(frames):
        tex_parts.append(f"({_set_tex(m, f)},\\ {word_tex(word[i:])})")
        text_parts.append(f"({_set_text(m, f)}, {word[i:] or EPS})")
    ok = len(frames) == len(word) + 1 and bool(frames[-1] & m.accept)
    if len(frames) < len(word) + 1:
        note = "rejected: every branch is stuck (active set ∅)"
    elif ok:
        hits = [m.label(q) for q in m.states if q in frames[-1] & m.accept]
        note = f"accepted: {', '.join(hits)} ∈ F"
    else:
        note = "rejected: " + ("no accepting state in the final active set" if m.kind == "nfa" else f"{_set_text(m, frames[-1])} ∉ F")
    return {"accepted": ok, "tex": r" \vdash ".join(tex_parts), "text": " ⊢ ".join(text_parts), "note": note}


def pick_trace_words(m, k=2):
    """Representative accepted and rejected test words (prefer mid-length, nonempty)."""
    def best(words):
        words = sorted(set(words), key=lambda w: (abs(len(w) - 4) + (len(w) == 0) * 3, w))
        return words[:1]
    acc = best([w for w, e in m.tests if e])
    rej = best([w for w, e in m.tests if not e])
    return acc + rej


# -----------------------------------------------------------------------------
# Data for the in-page JavaScript simulator
# -----------------------------------------------------------------------------
def js_data(m):
    data = {
        "kind": m.kind,
        "start": m.start,
        "accept": sorted(m.accept),
        "states": m.states,
        "tex": {q: m.tex(q) for q in m.states},
        "label": {q: m.label(q) for q in m.states},
    }
    if m.kind == "pda":
        from .machine import rule_text
        data.update({
            "rules": [dict(r, label=rule_text(r)) for r in m.rules],
            "acceptance": m.acceptance,
            "stack_limit": m.stack_limit,
            "stack_limit_base": m.stack_limit_base,
            "stack_limit_per_symbol": m.stack_limit_per_symbol,
            "max_configs": PDA_MAX_CONFIGS,
        })
    else:
        delta = {}
        for (q, sym), targets in m.delta.items():
            delta.setdefault(q, {})[sym] = targets
        data["delta"] = delta
    return data
