#!/usr/bin/env python3
"""
render_automaton.py

Validate, render, and simulate DFA, NFA, epsilon-NFA, product-DFA, and PDA
specifications as a dark academic SVG diagram plus a standalone interactive
HTML simulator.

Python standard library only.

    python scripts/render_automaton.py --spec specs/x.json --out artifacts/x.html --svg artifacts/x.svg

Exit codes: 0 success, 1 unreadable spec, 2 spec failed validation.
"""

import argparse
import html
import json
import math
import os
import re
import sys

FA_TYPES = ("dfa", "product_dfa", "nfa", "epsilon_nfa")
DFA_TYPES = ("dfa", "product_dfa")
PDA_TYPES = ("pda",)
KNOWN_TYPES = FA_TYPES + PDA_TYPES
PDA_ACCEPTANCE = ("final_and_empty", "final_state", "empty_stack")
EPSILON_SPELLINGS = ("\\epsilon", "epsilon", "eps", "\\varepsilon", "varepsilon", "ε", "ϵ", "λ")
PDA_MAX_CONFIGS = 20000

DEFAULT_TITLES = {
    "dfa": "Deterministic Finite Automaton",
    "product_dfa": "Product DFA",
    "nfa": "Nondeterministic Finite Automaton",
    "epsilon_nfa": "Epsilon-NFA",
    "pda": "Pushdown Automaton",
}


# -----------------------------------------------------------------------------
# Symbol helpers
# -----------------------------------------------------------------------------
def sanitize_dom_id(state_id):
    """'(p0, q0)' -> 'p0_q0'; '{q0, q1}' -> 'q0_q1'; '0%3' -> '0_3'."""
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "_", str(state_id))
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned if cleaned else "state"


def normalize_symbol(sym):
    """Strip whitespace and map every spelling of epsilon to 'ε'."""
    s = str(sym).strip()
    return "ε" if s in EPSILON_SPELLINGS else s


def is_epsilon(sym):
    return sym is None or normalize_symbol(sym) in ("ε", "")


def parse_and_normalize_symbols(symbols):
    """Accept a list, a comma-separated string, or a single symbol."""
    if isinstance(symbols, str):
        raw = [s.strip() for s in symbols.split(",")]
    elif isinstance(symbols, (list, tuple)):
        raw = [str(s).strip() for s in symbols]
    else:
        raw = [str(symbols).strip()]
    return [normalize_symbol(s) for s in raw if s]


def tokenize(text, vocabulary=()):
    """
    Split a string into symbols. Longest match against `vocabulary` wins
    (so multi-character names such as 'S1' stay whole); anything else is a
    single character. Whitespace is ignored. 'ε' alone means the empty string.
    """
    if isinstance(text, (list, tuple)):
        return [str(t) for t in text if not is_epsilon(t)]
    if is_epsilon(text):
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
            if s[i] not in ("ε", "ϵ"):
                out.append(s[i])
            i += 1
    return out


def stack_word(tokens):
    """Format a stack (top first) or pushed string the way the lecture writes it."""
    if not tokens:
        return "ε"
    return ("" if all(len(t) == 1 for t in tokens) else " ").join(tokens)


def normalize_pda_rule(rule, stack_alphabet=()):
    """Return {'read': 'a' or '', 'pop': [...], 'push': [...]} (lists are top-first)."""
    read = rule.get("read", rule.get("input", "ε"))
    read = "" if is_epsilon(read) else normalize_symbol(read)
    return {
        "read": read,
        "pop": tokenize(rule.get("pop", "ε"), stack_alphabet),
        "push": tokenize(rule.get("push", "ε"), stack_alphabet),
    }


def pda_rule_label(rule):
    return f"{rule['read'] or 'ε'}, {stack_word(rule['pop'])} → {stack_word(rule['push'])}"


# -----------------------------------------------------------------------------
# Validation
# -----------------------------------------------------------------------------
def validate_spec(spec):
    """
    Return a list of human-readable problems. An empty list means the spec is
    well formed. DFAs must be deterministic and total over the alphabet; PDA
    rules must use declared input and stack symbols.
    """
    errors = []
    if not isinstance(spec, dict):
        return ["Root element must be a JSON object"]

    mtype = spec.get("type", "dfa")
    if mtype not in KNOWN_TYPES:
        errors.append(f"Unknown type '{mtype}'; expected one of {', '.join(KNOWN_TYPES)}")
        return errors

    states = spec.get("states")
    if not isinstance(states, list) or not states:
        return errors + ["Missing or empty 'states' list"]
    ids, starts = [], 0
    for i, s in enumerate(states):
        if not isinstance(s, dict) or not isinstance(s.get("id"), str) or not s["id"]:
            errors.append(f"State {i} needs a non-empty string 'id'")
            continue
        if s["id"] in ids:
            errors.append(f"Duplicate state id '{s['id']}'")
        ids.append(s["id"])
        starts += bool(s.get("is_start"))
    if starts != 1:
        errors.append(f"Exactly one state needs is_start=true (found {starts})")
    id_set = set(ids)

    alphabet = spec.get("alphabet")
    if not isinstance(alphabet, list) or not alphabet:
        errors.append("Missing or empty 'alphabet' list")
        alphabet = []
    alphabet = [str(a) for a in alphabet]
    for a in alphabet:
        if is_epsilon(a):
            errors.append("ε is the empty string, not an alphabet symbol; remove it from 'alphabet'")
        elif len(a) != 1:
            errors.append(f"Alphabet symbol '{a}' must be a single character (the simulator reads one character per step)")
    sigma = set(alphabet)

    transitions = spec.get("transitions")
    if not isinstance(transitions, list):
        errors.append("Missing 'transitions' list")
        transitions = []

    if mtype in PDA_TYPES:
        errors += _validate_pda(spec, transitions, id_set, sigma)
    else:
        errors += _validate_fa(mtype, transitions, ids, id_set, sigma)

    tests = spec.get("test_cases", [])
    if not isinstance(tests, list):
        errors.append("'test_cases' must be a list")
        tests = []
    for i, tc in enumerate(tests):
        if not isinstance(tc, dict) or not isinstance(tc.get("input"), str) or not isinstance(tc.get("expected"), bool):
            errors.append(f"Test case {i} needs a string 'input' and a boolean 'expected'")
            continue
        bad = sorted(set(tc["input"]) - sigma)
        if bad:
            errors.append(f"Test case {i} input '{tc['input']}' uses symbols outside the alphabet: {bad}")
    return errors


def _validate_fa(mtype, transitions, ids, id_set, sigma):
    errors = []
    seen = {}
    for i, t in enumerate(transitions):
        if not isinstance(t, dict):
            errors.append(f"Transition {i} is not an object")
            continue
        src = t.get("from")
        if src not in id_set:
            errors.append(f"Transition {i}: source '{src}' is not a state")
        dsts = t.get("to") if isinstance(t.get("to"), list) else [t.get("to")]
        for d in dsts:
            if d not in id_set:
                errors.append(f"Transition {i}: target '{d}' is not a state")
        syms = parse_and_normalize_symbols(t.get("symbols", []))
        if not syms:
            errors.append(f"Transition {i}: no symbols")
        for sym in syms:
            if sym != "ε" and sym not in sigma:
                errors.append(f"Transition {i}: symbol '{sym}' is not in the alphabet {sorted(sigma)}")
            if mtype in DFA_TYPES:
                if sym == "ε":
                    errors.append(f"Transition {i}: a DFA cannot have ε-transitions (use type 'epsilon_nfa')")
                for d in dsts:
                    seen.setdefault((src, sym), set()).add(d)
    if mtype in DFA_TYPES:
        for q in ids:
            for a in sorted(sigma):
                targets = seen.get((q, a), set())
                if not targets:
                    errors.append(f"DFA is not total: δ({q}, {a}) is undefined (route it to a rejecting trap state)")
                elif len(targets) > 1:
                    errors.append(f"DFA is not deterministic: δ({q}, {a}) has targets {sorted(targets)}")
    return errors


def _validate_pda(spec, transitions, id_set, sigma):
    errors = []
    gamma = spec.get("stack_alphabet")
    if not isinstance(gamma, list) or not gamma:
        return ["A PDA needs a non-empty 'stack_alphabet' list"]
    gamma = [str(g) for g in gamma]
    if any(is_epsilon(g) for g in gamma):
        errors.append("ε cannot be a stack symbol")
    acceptance = spec.get("acceptance", "final_and_empty")
    if acceptance not in PDA_ACCEPTANCE:
        errors.append(f"'acceptance' must be one of {', '.join(PDA_ACCEPTANCE)}")
    for key in ("stack_limit", "stack_limit_base", "stack_limit_per_symbol"):
        val = spec.get(key)
        if val is not None and (not isinstance(val, int) or val < 0 or (key == "stack_limit" and val < 1)):
            errors.append(f"'{key}' must be a non-negative integer (stack_limit ≥ 1)")
    gset = set(gamma)
    for i, t in enumerate(transitions):
        if not isinstance(t, dict):
            errors.append(f"Transition {i} is not an object")
            continue
        for end in ("from", "to"):
            if t.get(end) not in id_set:
                errors.append(f"Transition {i}: {end} '{t.get(end)}' is not a state")
        rules = t.get("rules")
        if not isinstance(rules, list) or not rules:
            errors.append(f"Transition {i}: a PDA edge needs a non-empty 'rules' list of {{read, pop, push}}")
            continue
        for j, r in enumerate(rules):
            if not isinstance(r, dict):
                errors.append(f"Transition {i} rule {j} is not an object")
                continue
            nr = normalize_pda_rule(r, gamma)
            if nr["read"] and nr["read"] not in sigma:
                errors.append(f"Transition {i} rule {j}: read symbol '{nr['read']}' is not in the alphabet")
            for part in ("pop", "push"):
                bad = [g for g in nr[part] if g not in gset]
                if bad:
                    errors.append(f"Transition {i} rule {j}: {part} uses symbols {bad} outside stack_alphabet")
    return errors


# -----------------------------------------------------------------------------
# Simulation data and reference (Python) simulators
# -----------------------------------------------------------------------------
def build_simulation_data(spec):
    """Prepare the maps the HTML simulator and the Python simulators share."""
    mtype = spec.get("type", "dfa")
    label_map = {s["id"]: s.get("label", s["id"]) for s in spec.get("states", [])}
    start = next((s["id"] for s in spec.get("states", []) if s.get("is_start")), None)
    if start is None and spec.get("states"):
        start = spec["states"][0]["id"]
    accept = [s["id"] for s in spec.get("states", []) if s.get("is_accept")]
    data = {
        "type": mtype,
        "start_state": start,
        "accept_states": accept,
        "label_map": label_map,
        "alphabet": spec.get("alphabet", []),
    }

    if mtype in PDA_TYPES:
        gamma = [str(g) for g in spec.get("stack_alphabet", [])]
        rules = []
        for t in spec.get("transitions", []):
            for r in t.get("rules", []):
                nr = normalize_pda_rule(r, gamma)
                nr.update({"from": t["from"], "to": t["to"], "label": pda_rule_label(nr)})
                rules.append(nr)
        data.update({
            "rules": rules,
            "acceptance": spec.get("acceptance", "final_and_empty"),
            "stack_limit": spec.get("stack_limit"),
            "stack_limit_base": spec.get("stack_limit_base", 16),
            "stack_limit_per_symbol": spec.get("stack_limit_per_symbol", 2),
            "max_configs": PDA_MAX_CONFIGS,
        })
        return data

    trans_map, epsilon_map = {}, {sid: [] for sid in label_map}
    for t in spec.get("transitions", []):
        src = t["from"]
        dsts = t["to"] if isinstance(t["to"], list) else [t["to"]]
        for sym in parse_and_normalize_symbols(t.get("symbols", [])):
            bucket = trans_map.setdefault(f"{src},{sym}", [])
            for d in dsts:
                if d not in bucket:
                    bucket.append(d)
                if sym == "ε" and d not in epsilon_map.setdefault(src, []):
                    epsilon_map[src].append(d)
    data.update({"transition_map": trans_map, "epsilon_map": epsilon_map})
    return data


def simulate_fa(sim_data, word):
    """Active-set simulation with ε-closure (exact for DFA, NFA, ε-NFA)."""
    tmap, emap = sim_data["transition_map"], sim_data["epsilon_map"]

    def close(states):
        out, todo = set(states), list(states)
        while todo:
            for nxt in emap.get(todo.pop(), []):
                if nxt not in out:
                    out.add(nxt)
                    todo.append(nxt)
        return out

    active = close([sim_data["start_state"]])
    for sym in word:
        active = close({d for q in active for d in tmap.get(f"{q},{sym}", [])})
    return bool(active & set(sim_data["accept_states"]))


def simulate_pda(sim_data, word):
    """
    Breadth-first search over PDA configurations (state, position, stack).
    Returns {'accepted', 'witness', 'truncated'}. The search keeps stacks no
    taller than stack_limit, or else stack_limit_base + stack_limit_per_symbol·|w|
    (default 16 + 2|w|), and at most max_configs nodes;
    'truncated' reports whether a bound cut off part of the search, in which
    case a rejection is only a rejection within that bound.
    """
    rules = sim_data["rules"]
    limit = sim_data.get("stack_limit") or (
        sim_data.get("stack_limit_base", 16) + sim_data.get("stack_limit_per_symbol", 2) * len(word))
    cap = sim_data.get("max_configs", PDA_MAX_CONFIGS)
    accept = set(sim_data["accept_states"])
    mode = sim_data.get("acceptance", "final_and_empty")
    nodes = [(sim_data["start_state"], 0, (), -1, None)]
    truncated = False

    def moves(idx, reading):
        nonlocal truncated
        q, pos, stack, _, _ = nodes[idx]
        for r in rules:
            if r["from"] != q or bool(r["read"]) != reading:
                continue
            if reading and (pos >= len(word) or word[pos] != r["read"]):
                continue
            k = len(r["pop"])
            if tuple(stack[:k]) != tuple(r["pop"]):
                continue
            new_stack = tuple(r["push"]) + stack[k:]
            if len(new_stack) > limit:
                truncated = True
                continue
            yield (r["to"], pos + (1 if reading else 0), new_stack, idx, r["label"])

    def close(ids):
        nonlocal truncated
        seen = {nodes[i][:3] for i in ids}
        out, todo = list(ids), list(ids)
        while todo:
            for node in moves(todo.pop(), False):
                if node[:3] in seen:
                    continue
                if len(nodes) >= cap:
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
        q, pos, stack = nodes[i][:3]
        if pos != len(word):
            return False
        if mode == "final_state":
            return q in accept
        if mode == "empty_stack":
            return not stack
        return q in accept and not stack

    hit = next((i for i in frontier if ok(i)), None)
    witness = []
    while hit is not None and hit >= 0:
        q, pos, stack, parent, _ = nodes[hit]
        witness.append((q, word[pos:], list(stack)))
        hit = parent
    return {"accepted": bool(witness), "witness": witness[::-1], "truncated": truncated}


def simulate(spec_or_data, word):
    """Return True if the machine accepts `word` (spec or simulation data)."""
    data = spec_or_data if "label_map" in spec_or_data else build_simulation_data(spec_or_data)
    if data["type"] in PDA_TYPES:
        return simulate_pda(data, word)["accepted"]
    return simulate_fa(data, word)


# -----------------------------------------------------------------------------
# SVG generation
# -----------------------------------------------------------------------------
LINE_HEIGHT = 17


def compute_node_radius_and_font(label, user_radius=None):
    """Adaptive radius r = max(base, 10 + 3·len) so composite labels never clip."""
    n = len(str(label))
    base_r = int(user_radius) if (user_radius and int(user_radius) > 0) else 26
    r = max(base_r, int(round(10 + 3.0 * n)))
    if n <= 4:
        font = 16.0
    elif n <= 6:
        font = 15.0
    elif n <= 8:
        font = 13.5
    elif n <= 11:
        font = 12.0
    else:
        font = max(10.0, 16.0 - 0.5 * (n - 3))
    return r, font


def _text(x, y, lines, anchor="middle", valign="center", css="trans-label"):
    """Emit a (possibly multi-line) SVG label. valign: center | up | down."""
    k = len(lines)
    if valign == "up":
        y0 = y - (k - 1) * LINE_HEIGHT
    elif valign == "down":
        y0 = y
    else:
        y0 = y - (k - 1) * LINE_HEIGHT / 2
    anchor_css = "" if anchor == "middle" else f' style="text-anchor: {anchor};"'
    if k == 1:
        return f'    <text x="{x:.1f}" y="{y0:.1f}" class="{css}"{anchor_css}>{html.escape(lines[0])}</text>'
    spans = "".join(
        f'<tspan x="{x:.1f}" y="{y0 + i * LINE_HEIGHT:.1f}">{html.escape(line)}</tspan>'
        for i, line in enumerate(lines)
    )
    return f'    <text class="{css}"{anchor_css}>{spans}</text>'


def _edge_lines(spec, t):
    if spec.get("type") in PDA_TYPES:
        gamma = [str(g) for g in spec.get("stack_alphabet", [])]
        return [pda_rule_label(normalize_pda_rule(r, gamma)) for r in t.get("rules", [])]
    return [", ".join(parse_and_normalize_symbols(t.get("symbols", [])))]


def generate_svg(spec):
    """Dark academic diagram: double-circle finals, floating start arrow, curved edges."""
    states = spec.get("states", [])
    transitions = spec.get("transitions", [])
    width = spec.get("width", 800)
    height = spec.get("height", 360)
    is_pda = spec.get("type") in PDA_TYPES

    user_radius = spec.get("node_radius")
    default_r = max([compute_node_radius_and_font(s.get("label", s["id"]), user_radius)[0] for s in states] or [26])
    for s in states:
        s["_radius"] = s.get("radius", default_r)
        s["_font_size"] = s.get("font_size", compute_node_radius_and_font(s.get("label", s["id"]), user_radius)[1])
    state_map = {s["id"]: s for s in states}

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" class="automaton-diagram">',
        """  <defs>
    <marker id="tikz-arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#f0f6fc" />
    </marker>
    <style>
      .bg { fill: #07090e; }
      .state-circle { fill: #07090e; stroke: #f0f6fc; stroke-width: 1.6px; }
      .state-circle-inner { fill: none; stroke: #f0f6fc; stroke-width: 1.4px; }
      .state-label { font-family: "Latin Modern Math", "STIX Two Text", "Computer Modern", "Times New Roman", serif;
        font-size: 16px; fill: #f0f6fc; text-anchor: middle; dominant-baseline: central; }
      .trans-edge { fill: none; stroke: #f0f6fc; stroke-width: 1.4px; stroke-linecap: round; marker-end: url(#tikz-arrow); }
      .trans-label { font-family: "Latin Modern Math", "STIX Two Text", "Computer Modern", "Times New Roman", serif;
        font-size: """ + ("14px" if is_pda else "15px") + """; fill: #f0f6fc; text-anchor: middle; dominant-baseline: central;
        font-style: italic; paint-order: stroke fill; stroke: #07090e; stroke-width: 4px; stroke-linejoin: round; }
      .start-arrow { fill: none; stroke: #f0f6fc; stroke-width: 1.5px; marker-end: url(#tikz-arrow); }
    </style>
  </defs>""",
        f'  <rect class="bg" x="0" y="0" width="{width}" height="{height}" />',
        '  <g class="transitions-layer">',
    ]

    for t in transitions:
        src_id, dst_id = t["from"], t["to"]
        if isinstance(dst_id, list) or src_id not in state_map or dst_id not in state_map:
            continue
        src, dst = state_map[src_id], state_map[dst_id]
        r_src, r_dst = src["_radius"], dst["_radius"]
        lines = _edge_lines(spec, t)
        x1, y1, x2, y2 = src["x"], src["y"], dst["x"], dst["y"]

        if src_id == dst_id:
            loop = t.get("loop", "top" if y1 < height / 2 else "bottom")
            r = r_src
            if loop == "top":
                path = (x1 - 10, y1 - r, x1 - 26, y1 - r - 42, x1 + 26, y1 - r - 42, x1 + 10, y1 - r)
                label = _text(x1, y1 - r - 44, lines, valign="up")
            elif loop == "left":
                path = (x1 - r, y1 + 10, x1 - r - 42, y1 + 26, x1 - r - 42, y1 - 26, x1 - r, y1 - 10)
                label = _text(x1 - r - 40, y1, lines, anchor="end")
            elif loop == "right":
                path = (x1 + r, y1 - 10, x1 + r + 42, y1 - 26, x1 + r + 42, y1 + 26, x1 + r, y1 + 10)
                label = _text(x1 + r + 40, y1, lines, anchor="start")
            else:
                path = (x1 + 10, y1 + r, x1 + 26, y1 + r + 42, x1 - 26, y1 + r + 42, x1 - 10, y1 + r)
                label = _text(x1, y1 + r + 44, lines, valign="down")
            out.append('    <path d="M {} {} C {} {}, {} {}, {} {}" class="trans-edge" />'.format(*path))
            out.append(label)
            continue

        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy)
        if dist < 1e-4:
            continue
        ux, uy = dx / dist, dy / dist
        nx, ny = -uy, ux

        curve = t.get("curve", 0)
        if curve == 0:
            reverse = [o for o in transitions if o["from"] == dst_id and o["to"] == src_id]
            if any(o.get("curve", 0) == 0 for o in reverse):
                curve = 32.0
            elif not reverse:
                for sid, other in state_map.items():
                    if sid in (src_id, dst_id):
                        continue
                    pox, poy = other["x"] - x1, other["y"] - y1
                    proj = pox * ux + poy * uy
                    if 20 < proj < dist - 20 and abs(pox * nx + poy * ny) < other["_radius"] + 15:
                        curve = 65.0 if (y1 + y2) / 2 >= height / 2 else -65.0
                        break
        if 0.0 < abs(curve) <= 1.0:
            curve *= dist

        extra = (len(lines) - 1) * LINE_HEIGHT / 2
        if curve == 0:
            p1x, p1y = x1 + ux * r_src, y1 + uy * r_src
            p2x, p2y = x2 - ux * (r_dst + 1), y2 - uy * (r_dst + 1)
            off = t.get("label_offset", 14)
            off += extra if off >= 0 else -extra
            lx, ly = (p1x + p2x) / 2 + nx * off, (p1y + p2y) / 2 + ny * off
            out.append(f'    <line x1="{p1x:.1f}" y1="{p1y:.1f}" x2="{p2x:.1f}" y2="{p2y:.1f}" class="trans-edge" />')
        else:
            cx, cy = (x1 + x2) / 2 + nx * curve, (y1 + y2) / 2 + ny * curve
            a1 = math.atan2(cy - y1, cx - x1)
            a2 = math.atan2(cy - y2, cx - x2)
            p1x, p1y = x1 + math.cos(a1) * r_src, y1 + math.sin(a1) * r_src
            p2x, p2y = x2 + math.cos(a2) * (r_dst + 1), y2 + math.sin(a2) * (r_dst + 1)
            mx, my = 0.25 * p1x + 0.5 * cx + 0.25 * p2x, 0.25 * p1y + 0.5 * cy + 0.25 * p2y
            sign = 1 if curve >= 0 else -1
            off = t.get("label_offset", 16) + extra
            lx, ly = mx + nx * sign * off, my + ny * sign * off
            out.append(f'    <path d="M {p1x:.1f} {p1y:.1f} Q {cx:.1f} {cy:.1f} {p2x:.1f} {p2y:.1f}" class="trans-edge" />')
        out.append(_text(lx, ly, lines))

    out.append("  </g>")
    out.append('  <g class="nodes-layer">')
    for s in states:
        sid, x, y, r = s["id"], s["x"], s["y"], s["_radius"]
        out.append(f'    <g class="node-group" id="node-{sanitize_dom_id(sid)}" data-state-id="{html.escape(str(sid))}">')
        if s.get("is_start"):
            out.append(f'      <line x1="{x - r - 26:.1f}" y1="{y}" x2="{x - r - 1:.1f}" y2="{y}" class="start-arrow" />')
        out.append(f'      <circle cx="{x}" cy="{y}" r="{r}" class="state-circle" />')
        if s.get("is_accept"):
            out.append(f'      <circle cx="{x}" cy="{y}" r="{r - 4.5}" class="state-circle-inner" />')
        out.append(f'      <text x="{x}" y="{y + 0.5}" class="state-label" style="font-size: {s["_font_size"]}px;">{html.escape(str(s.get("label", sid)))}</text>')
        out.append("    </g>")
    out.append("  </g>")
    out.append("</svg>")
    return "\n".join(out)


# -----------------------------------------------------------------------------
# HTML simulator
# -----------------------------------------------------------------------------
HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>__TITLE__</title>
  <style>
    :root { --bg: #0d1117; --card: #161b22; --border: #30363d; --text: #c9d1d9; --heading: #f0f6fc;
            --accent: #58a6ff; --success: #3fb950; --danger: #f85149; --muted: #8b949e; }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { background: var(--bg); color: var(--text); padding: 24px 16px; min-height: 100vh;
           font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif;
           display: flex; flex-direction: column; align-items: center; }
    .container { width: 100%; max-width: 980px; display: flex; flex-direction: column; gap: 20px; }
    .header { text-align: center; }
    .header h1 { color: var(--heading); font-family: "STIX Two Text", "Times New Roman", serif; font-size: 1.5rem; font-weight: 600; margin-bottom: 6px; }
    .header p { color: var(--muted); font-family: "STIX Two Text", "Times New Roman", serif; font-size: 1rem; font-style: italic; }
    .canvas-card { background: #07090e; border: 1px solid var(--border); border-radius: 8px; padding: 16px;
                   display: flex; justify-content: center; overflow-x: auto; }
    svg.automaton-diagram { max-width: 100%; height: auto; user-select: none; }
    .simulator-card { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 18px 22px;
                      display: flex; flex-direction: column; gap: 14px; }
    .sim-title { font-size: 0.95rem; font-weight: 600; color: var(--heading); }
    .sim-hint { font-size: 0.8rem; color: var(--muted); }
    .sim-controls { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
    .sim-input { flex: 1; min-width: 180px; background: var(--bg); border: 1px solid var(--border); border-radius: 6px;
                 padding: 8px 12px; color: var(--heading); font-family: "Courier New", monospace; font-size: 1rem; outline: none; }
    .sim-input:focus { border-color: var(--accent); }
    .btn { background: #21262d; color: var(--text); border: 1px solid var(--border); padding: 8px 16px; border-radius: 6px;
           cursor: pointer; font-size: 0.9rem; }
    .btn:hover { background: #30363d; color: #fff; }
    .btn-primary { background: #238636; border-color: #2ea043; color: #fff; }
    .tape-display { display: flex; gap: 4px; min-height: 48px; padding: 8px 12px; background: #090d13;
                    border: 1px solid #21262d; border-radius: 6px; overflow-x: auto; }
    .tape-cell { min-width: 34px; height: 34px; border: 1px solid var(--border); border-radius: 4px; display: flex;
                 align-items: center; justify-content: center; font-family: "Courier New", monospace; font-weight: bold;
                 font-size: 1.1rem; color: var(--muted); background: var(--card); }
    .tape-cell.active { background: rgba(88,166,255,0.18); border-color: var(--accent); color: var(--accent); }
    .tape-cell.consumed { opacity: 0.45; text-decoration: line-through; }
    .status-row { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; font-size: 0.9rem; }
    .status-badge { padding: 4px 10px; border-radius: 12px; font-weight: 600; font-size: 0.8rem; text-transform: uppercase;
                    letter-spacing: 0.5px; white-space: nowrap; }
    .badge-ready { background: #21262d; color: var(--muted); }
    .badge-running { background: rgba(88,166,255,0.15); color: var(--accent); border: 1px solid var(--accent); }
    .badge-accepted { background: rgba(63,185,80,0.15); color: var(--success); border: 1px solid var(--success); }
    .badge-rejected { background: rgba(248,81,73,0.15); color: var(--danger); border: 1px solid var(--danger); }
    .step-trace { font-family: "Courier New", monospace; font-size: 0.85rem; color: var(--muted); word-break: break-word; }
    .ok { color: var(--success); font-weight: bold; }
    .bad { color: var(--danger); font-weight: bold; }
    .config-panel { font-family: "Courier New", monospace; font-size: 0.85rem; color: var(--text); }
    .config-panel:empty { display: none; }
    .config-panel ul { list-style: none; display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
    .config-panel li { background: #0d1117; border: 1px solid var(--border); border-radius: 4px; padding: 3px 8px; }
    .node-group.active circle.state-circle { stroke: var(--accent) !important; stroke-width: 2.8px !important;
                                             filter: drop-shadow(0 0 6px rgba(88,166,255,0.7)); }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>__TITLE__</h1>
      <p>__SUBTITLE__</p>
    </div>
    <div class="canvas-card">
__SVG_CONTENT__
    </div>
    <div class="simulator-card">
      <div class="sim-title">Interactive Simulator</div>
      <div class="sim-hint">Type a string and press Enter or Reset (leave empty to test ε). Step consumes one symbol, Back undoes it, Play animates.</div>
      <div class="sim-controls">
        <input type="text" id="strInput" class="sim-input" aria-label="Input string" placeholder="input string" value="__SAMPLE_INPUT__">
        <button id="btnBack" class="btn">Back</button>
        <button id="btnStep" class="btn btn-primary">Step</button>
        <button id="btnAuto" class="btn">Play</button>
        <button id="btnReset" class="btn">Reset</button>
      </div>
      <div class="tape-display" id="tapeDisplay"></div>
      <div class="status-row">
        <div class="step-trace" id="stepTrace"></div>
        <div class="status-badge badge-ready" id="statusBadge">Ready</div>
      </div>
      <div class="config-panel" id="configPanel"></div>
    </div>
  </div>
  <script>
    const AUTOMATON_SPEC = __AUTOMATON_SPEC_JSON__;
/*CORE-BEGIN*/
__CORE_JS__
/*CORE-END*/
__UI_JS__
  </script>
</body>
</html>
"""

# Pure functions only (no DOM): the test suite runs this block in Node.
FA_CORE_JS = r"""
function getLabel(id) { return (AUTOMATON_SPEC.label_map && AUTOMATON_SPEC.label_map[id]) || id; }
function isSetType() { return AUTOMATON_SPEC.type === "nfa" || AUTOMATON_SPEC.type === "epsilon_nfa"; }
function formatStateSet(set) {
  if (!set || set.size === 0) return "∅";
  const ids = Array.from(set).sort();
  if (ids.length === 1 && !isSetType()) return getLabel(ids[0]);
  return "{" + ids.map(getLabel).join(", ") + "}";
}
function epsilonClosure(states) {
  const out = new Set(states), todo = Array.from(states);
  while (todo.length) {
    for (const nxt of (AUTOMATON_SPEC.epsilon_map[todo.pop()] || [])) {
      if (!out.has(nxt)) { out.add(nxt); todo.push(nxt); }
    }
  }
  return out;
}
function stepSetOnSymbol(active, sym) {
  const direct = new Set();
  for (const q of active) for (const d of (AUTOMATON_SPEC.transition_map[q + "," + sym] || [])) direct.add(d);
  return epsilonClosure(direct);
}
function startFrame(input) { return { pos: 0, active: epsilonClosure([AUTOMATON_SPEC.start_state]) }; }
function nextFrame(frame, input) { return { pos: frame.pos + 1, active: stepSetOnSymbol(frame.active, input[frame.pos]) }; }
function frameDead(frame) { return frame.active.size === 0; }
function frameAccepts(frame, input) {
  return frame.pos === input.length && Array.from(frame.active).some(q => AUTOMATON_SPEC.accept_states.includes(q));
}
function frameStates(frame) { return frame.active; }
function accepts(input) {
  let f = startFrame(input);
  while (f.pos < input.length && !frameDead(f)) f = nextFrame(f, input);
  return { accepted: frameAccepts(f, input), truncated: false };
}
"""

PDA_CORE_JS = r"""
function getLabel(id) { return (AUTOMATON_SPEC.label_map && AUTOMATON_SPEC.label_map[id]) || id; }
function stackWord(tokens) {
  if (!tokens.length) return "ε";
  return tokens.join(tokens.every(t => t.length === 1) ? "" : " ");
}
function newRun(input) {
  const limit = AUTOMATON_SPEC.stack_limit ||
    (AUTOMATON_SPEC.stack_limit_base + AUTOMATON_SPEC.stack_limit_per_symbol * input.length);
  return { input, limit, nodes: [], truncated: false };
}
function moves(run, idx, reading) {
  const n = run.nodes[idx], out = [];
  for (const r of AUTOMATON_SPEC.rules) {
    if (r.from !== n.state || (r.read !== "") !== reading) continue;
    if (reading && (n.pos >= run.input.length || run.input[n.pos] !== r.read)) continue;
    const k = r.pop.length;
    if (k > n.stack.length) continue;
    let match = true;
    for (let i = 0; i < k; i++) if (n.stack[i] !== r.pop[i]) { match = false; break; }
    if (!match) continue;
    const stack = r.push.concat(n.stack.slice(k));
    if (stack.length > run.limit) { run.truncated = true; continue; }
    out.push({ state: r.to, pos: n.pos + (reading ? 1 : 0), stack, parent: idx, rule: r.label });
  }
  return out;
}
function nodeKey(n) { return n.state + "\u0001" + n.pos + "\u0001" + n.stack.join("\u0002"); }
function closeIds(run, ids) {
  const seen = new Set(ids.map(i => nodeKey(run.nodes[i])));
  const out = ids.slice(), todo = ids.slice();
  while (todo.length) {
    for (const node of moves(run, todo.pop(), false)) {
      const key = nodeKey(node);
      if (seen.has(key)) continue;
      if (run.nodes.length >= AUTOMATON_SPEC.max_configs) { run.truncated = true; return out; }
      seen.add(key); run.nodes.push(node); out.push(run.nodes.length - 1); todo.push(run.nodes.length - 1);
    }
  }
  return out;
}
function startFrame(input) {
  const run = newRun(input);
  run.nodes.push({ state: AUTOMATON_SPEC.start_state, pos: 0, stack: [], parent: -1, rule: null });
  return { run, pos: 0, ids: closeIds(run, [0]) };
}
function nextFrame(frame, input) {
  const run = frame.run, seen = new Set(), next = [];
  for (const i of frame.ids) {
    for (const node of moves(run, i, true)) {
      const key = nodeKey(node);
      if (!seen.has(key)) { seen.add(key); run.nodes.push(node); next.push(run.nodes.length - 1); }
    }
  }
  return { run, pos: frame.pos + 1, ids: closeIds(run, next) };
}
function frameDead(frame) { return frame.ids.length === 0; }
function nodeAccepts(n, input) {
  if (n.pos !== input.length) return false;
  const fin = AUTOMATON_SPEC.accept_states.includes(n.state), empty = n.stack.length === 0;
  if (AUTOMATON_SPEC.acceptance === "final_state") return fin;
  if (AUTOMATON_SPEC.acceptance === "empty_stack") return empty;
  return fin && empty;
}
function acceptingId(frame, input) {
  const hit = frame.ids.find(i => nodeAccepts(frame.run.nodes[i], input));
  return hit === undefined ? null : hit;
}
function frameAccepts(frame, input) { return acceptingId(frame, input) !== null; }
function frameStates(frame) { return new Set(frame.ids.map(i => frame.run.nodes[i].state)); }
function formatConfig(n, input) {
  return "(" + getLabel(n.state) + ", " + (input.slice(n.pos) || "ε") + ", " + stackWord(n.stack) + ")";
}
function witness(frame, input) {
  const chain = [];
  for (let i = acceptingId(frame, input); i !== null && i >= 0; i = frame.run.nodes[i].parent) chain.push(frame.run.nodes[i]);
  return chain.reverse().map(n => formatConfig(n, input));
}
function accepts(input) {
  let f = startFrame(input);
  while (f.pos < input.length && !frameDead(f)) f = nextFrame(f, input);
  return { accepted: frameAccepts(f, input), truncated: f.run.truncated, witness: witness(f, input) };
}
"""

UI_JS = r"""
const isPda = AUTOMATON_SPEC.type === "pda";
const $ = id => document.getElementById(id);
const strInput = $("strInput"), tapeDisplay = $("tapeDisplay"), stepTrace = $("stepTrace"),
      statusBadge = $("statusBadge"), configPanel = $("configPanel"), btnAuto = $("btnAuto");
let input = "", frames = [], timer = null;

function esc(s) { return String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c])); }
function sanitizeId(id) { return String(id).replace(/[^a-zA-Z0-9_-]/g, "_").replace(/_+/g, "_").replace(/^_+|_+$/g, "") || "state"; }
function stopTimer() { if (timer) { clearInterval(timer); timer = null; btnAuto.textContent = "Play"; } }
function current() { return frames[frames.length - 1]; }
function finished(f) { return f.pos >= input.length || frameDead(f); }

function render() {
  const f = current();
  document.querySelectorAll(".node-group").forEach(el => el.classList.remove("active"));
  for (const q of frameStates(f)) { const el = $("node-" + sanitizeId(q)); if (el) el.classList.add("active"); }

  tapeDisplay.innerHTML = "";
  const cells = input.length ? input.split("") : ["ε"];
  cells.forEach((ch, i) => {
    const cell = document.createElement("div");
    cell.className = "tape-cell" + (i < f.pos ? " consumed" : (i === f.pos || !input.length ? " active" : ""));
    cell.textContent = ch;
    tapeDisplay.appendChild(cell);
  });

  let badge = ["running", "Step " + f.pos + " / " + input.length], verdict = "";
  if (finished(f)) {
    const ok = f.pos === input.length && frameAccepts(f, input);
    badge = ok ? ["accepted", "Accepted"] : ["rejected", frameDead(f) ? "Rejected (stuck)" : "Rejected"];
    verdict = ok ? ' <span class="ok">✓ accepted</span>' : ' <span class="bad">✗ rejected</span>';
  }
  statusBadge.className = "status-badge badge-" + badge[0];
  statusBadge.textContent = badge[1];

  if (!isPda) {
    const trace = frames.map(fr => "(" + formatStateSet(fr.active) + ", " + (input.slice(fr.pos) || "ε") + ")");
    stepTrace.innerHTML = esc(trace.join(" ⊢ ")) + verdict;
    configPanel.innerHTML = "";
    return;
  }
  const shown = f.ids.slice(0, 12).map(i => "<li>" + esc(formatConfig(f.run.nodes[i], input)) + "</li>").join("");
  const more = f.ids.length > 12 ? "<li>… " + (f.ids.length - 12) + " more</li>" : "";
  configPanel.innerHTML = "Reachable configurations (state, unread input, stack top→bottom): " + f.ids.length +
    "<ul>" + shown + more + "</ul>" +
    (f.run.truncated ? '<div class="bad">Search bounded (stack height ≤ ' + f.run.limit + '); a rejection holds only within this bound.</div>' : "");
  if (finished(f) && f.pos === input.length && frameAccepts(f, input)) {
    stepTrace.innerHTML = "Witness: " + esc(witness(f, input).join(" ⊢ ")) + verdict;
  } else {
    stepTrace.innerHTML = (finished(f) ? "No accepting branch: every computation path is stuck or ends outside the acceptance condition." : "Exploring all nondeterministic branches.") + verdict;
  }
}

function reset() { stopTimer(); input = strInput.value.trim(); frames = [startFrame(input)]; render(); }
function step() {
  if (finished(current())) return false;
  frames.push(nextFrame(current(), input)); render();
  return !finished(current());
}
function back() { stopTimer(); if (frames.length > 1) { frames.pop(); render(); } }

$("btnStep").addEventListener("click", () => { if (finished(current()) || strInput.value.trim() !== input) reset(); else step(); });
$("btnBack").addEventListener("click", back);
$("btnReset").addEventListener("click", reset);
btnAuto.addEventListener("click", () => {
  if (timer) return stopTimer();
  if (finished(current()) || strInput.value.trim() !== input) reset();
  btnAuto.textContent = "Pause";
  timer = setInterval(() => { if (!step()) stopTimer(); }, 700);
});
strInput.addEventListener("keydown", e => { if (e.key === "Enter") reset(); });
reset();
"""


def core_js_for(mtype):
    return PDA_CORE_JS if mtype in PDA_TYPES else FA_CORE_JS


def compile_automaton(spec, out_html_path, out_svg_path=None):
    """Write the standalone SVG (optional) and interactive HTML for `spec`."""
    svg = generate_svg(spec)
    data = build_simulation_data(spec)
    mtype = spec.get("type", "dfa")

    if out_svg_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_svg_path)), exist_ok=True)
        with open(out_svg_path, "w", encoding="utf-8") as f:
            f.write(svg)

    title = spec.get("title", DEFAULT_TITLES.get(mtype, "Automaton"))
    subtitle = spec.get("subtitle", "")
    page = (HTML_TEMPLATE
            .replace("__TITLE__", html.escape(title))
            .replace("__SUBTITLE__", html.escape(subtitle))
            .replace("__SAMPLE_INPUT__", html.escape(spec.get("sample_input", "")))
            .replace("__SVG_CONTENT__", svg)
            .replace("__CORE_JS__", core_js_for(mtype))
            .replace("__UI_JS__", UI_JS)
            .replace("__AUTOMATON_SPEC_JSON__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))

    os.makedirs(os.path.dirname(os.path.abspath(out_html_path)), exist_ok=True)
    with open(out_html_path, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"Generated {mtype} artifact:\n  HTML: {out_html_path}")
    if out_svg_path:
        print(f"  SVG:  {out_svg_path}")


# -----------------------------------------------------------------------------
# Layout
# -----------------------------------------------------------------------------
def apply_grid_layout(spec, rows, cols):
    """Place states on an R x C grid (row/col or grid_pos keys override order)."""
    states = spec.get("states", [])
    width = spec.setdefault("width", 840 if cols >= 3 else 800)
    height = spec.setdefault("height", 420 if rows >= 3 else (380 if rows == 2 else 360))
    mx, my = 140, 90
    sx = (width - 2 * mx) / (cols - 1) if cols > 1 else 0
    sy = (height - 2 * my) / (rows - 1) if rows > 1 else 0
    for i, s in enumerate(states):
        if "grid_pos" in s:
            r, c = s["grid_pos"]
        elif "row" in s and "col" in s:
            r, c = s["row"], s["col"]
        else:
            r, c = divmod(i, cols)
        s["x"], s["y"] = round(mx + c * sx), round(my + r * sy)
    return spec


def auto_layout(spec, layout_type="auto"):
    """Fill in coordinates. 'auto' keeps explicit coordinates when every state has them."""
    states = spec.get("states", [])
    n = len(states)
    if n == 0:
        return spec
    if layout_type == "auto" and all("x" in s and "y" in s for s in states):
        return spec

    width, height = spec.get("width", 800), spec.get("height", 360)
    grid = re.match(r"^grid_(\d+)x(\d+)$", layout_type)
    if grid:
        return apply_grid_layout(spec, int(grid.group(1)), int(grid.group(2)))
    if layout_type == "auto" and (spec.get("type") == "product_dfa" or "product_meta" in spec) and n in (4, 6, 9):
        return apply_grid_layout(spec, *{4: (2, 2), 6: (2, 3), 9: (3, 3)}[n])

    if layout_type == "circle" or (layout_type == "auto" and n in (5, 7, 8)):
        cx, cy = width / 2, height / 2 + 10
        radius = min(width, height) * 0.32
        for i, s in enumerate(states):
            angle = -math.pi / 2 + 2 * math.pi * i / n
            s["x"], s["y"] = round(cx + radius * math.cos(angle)), round(cy + radius * math.sin(angle))
        return spec

    margin = 120
    step = (width - 2 * margin) / (n - 1) if n > 1 else 0
    for i, s in enumerate(states):
        s["x"], s["y"] = round(margin + i * step), round(height / 2)
    return spec


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate and render DFA/NFA/ε-NFA/product-DFA/PDA specs as SVG + interactive HTML.")
    parser.add_argument("--spec", required=True, help="machine JSON specification")
    parser.add_argument("--out", required=True, help="output HTML simulator")
    parser.add_argument("--svg", help="optional output SVG diagram")
    parser.add_argument("--layout", default="auto", help="auto | linear | circle | grid_RxC (e.g. grid_2x3)")
    parser.add_argument("--no-validate", action="store_true", help="render even if validation fails (drafts only)")
    args = parser.parse_args(argv)

    try:
        with open(args.spec, "r", encoding="utf-8") as f:
            spec = json.load(f)
    except (OSError, json.JSONDecodeError) as err:
        print(f"Cannot read spec {args.spec}: {err}", file=sys.stderr)
        return 1

    problems = validate_spec(spec)
    if problems and not args.no_validate:
        print(f"Spec {args.spec} failed validation:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 2

    failures = []
    data = build_simulation_data(spec)
    for tc in spec.get("test_cases", []):
        if simulate(data, tc["input"]) != tc["expected"]:
            failures.append(tc)
    if failures and not args.no_validate:
        print(f"Spec {args.spec}: {len(failures)} test case(s) disagree with the machine:", file=sys.stderr)
        for tc in failures[:10]:
            print(f"  - '{tc['input'] or 'ε'}' expected {'accept' if tc['expected'] else 'reject'}", file=sys.stderr)
        return 2

    compile_automaton(auto_layout(spec, args.layout), args.out, args.svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
