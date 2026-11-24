"""Automatic state placement. Explicit coordinates always win."""

import math
import re

DX, DY = 170, 130


def _successors(m):
    succ = {q: [] for q in m.states}
    for a, b, _ in m.edges():
        if a != b and b not in succ.get(a, []):
            succ.setdefault(a, []).append(b)
    return succ


def layered(m):
    """Columns = BFS distance from the start; unreachable states go in a last column."""
    succ = _successors(m)
    depth, order = {m.start: 0}, [m.start]
    for q in order:
        for nxt in succ.get(q, []):
            if nxt not in depth:
                depth[nxt] = depth[q] + 1
                order.append(nxt)
    last = max(depth.values(), default=0) + 1
    for q in m.states:
        if q not in depth:
            depth[q] = last
            order.append(q)
    columns = {}
    for q in order:
        columns.setdefault(depth[q], []).append(q)
    # Trap-like states (only self-loops out, not accepting) drift to the bottom of their column.
    for col in columns.values():
        col.sort(key=lambda q: (not succ.get(q) and q not in m.accept and q != m.start))
    tallest = max(len(c) for c in columns.values())
    pos = {}
    for c, col in columns.items():
        offset = (tallest - len(col)) * DY / 2
        for r, q in enumerate(col):
            pos[q] = (c * DX, offset + r * DY)
    return pos


def grid(m, rows=None, cols=None):
    """Product machines: labels '(p, q)' give row p and column q; otherwise fill row-major."""
    pairs = [re.fullmatch(r"\(\s*(.+?)\s*,\s*(.+?)\s*\)", m.label(q)) for q in m.states]
    if all(pairs):
        r_keys = list(dict.fromkeys(p.group(1) for p in pairs))
        c_keys = list(dict.fromkeys(p.group(2) for p in pairs))
        return {q: (c_keys.index(p.group(2)) * DX, r_keys.index(p.group(1)) * DY) for q, p in zip(m.states, pairs)}
    cols = cols or math.ceil(math.sqrt(len(m.states)))
    return {q: ((i % cols) * DX, (i // cols) * DY) for i, q in enumerate(m.states)}


def circle(m):
    n = len(m.states)
    radius = max(110, DX * n / (2 * math.pi))
    return {q: (radius * math.cos(-math.pi + 2 * math.pi * i / n), radius * math.sin(-math.pi + 2 * math.pi * i / n))
            for i, q in enumerate(m.states)}


def linear(m):
    return {q: (i * DX, 0) for i, q in enumerate(m.states)}


def apply(m, how="auto"):
    """Fill m.pos. 'auto' keeps explicit coordinates; a named layout overrides them."""
    override = how != "auto"
    if not override and m.states and all(q in m.pos for q in m.states):
        return
    if how == "auto":
        how = "grid" if m.type == "product_dfa" else "layered"
    match = re.fullmatch(r"grid_(\d+)x(\d+)", how)
    if match:
        pos = grid(m, int(match.group(1)), int(match.group(2)))
    else:
        pos = {"layered": layered, "grid": grid, "circle": circle, "linear": linear}.get(how, layered)(m)
    for q in m.states:
        if override or q not in m.pos:
            m.pos[q] = pos[q]
