"""State-diagram SVG in a textbook style (italic math identifiers, real subscripts)."""

import html
import math
import re

from .machine import label_segments

LINE = 18
MATH_FONT = "'KaTeX_Math', 'Latin Modern Math', 'STIX Two Math', 'Cambria Math', 'Times New Roman', serif"
MAIN_FONT = "'KaTeX_Main', 'Latin Modern Roman', 'STIX Two Text', 'Cambria', 'Times New Roman', serif"

STYLE = f"""
  .bg {{ fill: var(--canvas, #101114); }}
  .st {{ fill: var(--canvas, #101114); stroke: var(--ink, #ebe7de); stroke-width: 1.4; }}
  .st-in {{ fill: none; stroke: var(--ink, #ebe7de); stroke-width: 1.2; }}
  .edge {{ fill: none; stroke: var(--ink, #ebe7de); stroke-width: 1.25; }}
  .lbl {{ font-family: {MAIN_FONT}; font-size: 17px; fill: var(--ink, #ebe7de); text-anchor: middle;
          dominant-baseline: central; paint-order: stroke; stroke: var(--canvas, #101114); stroke-width: 5px;
          stroke-linejoin: round; }}
  .st-lbl {{ font-family: {MAIN_FONT}; font-size: 19px; fill: var(--ink, #ebe7de); text-anchor: middle;
             dominant-baseline: central; }}
  .it {{ font-family: {MATH_FONT}; font-style: italic; }}
  .node.active .st {{ stroke: var(--accent, #e3b341); stroke-width: 2.6; }}
  .node.active .st-in {{ stroke: var(--accent, #e3b341); }}
  .node.active .st-lbl {{ fill: var(--accent, #e3b341); }}
"""


def dom_id(q):
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "_", str(q))
    return re.sub(r"_+", "_", cleaned).strip("_") or "state"


def _math_spans(text):
    """Edge-label text -> tspans: letters (and ε) italic, digits/punctuation upright."""
    out = []
    for tok in re.findall(r"[A-Za-zεϵ]+|[^A-Za-zεϵ]+", text):
        if re.match(r"[A-Za-zεϵ]", tok):
            out.append(f'<tspan class="it">{html.escape(tok)}</tspan>')
        else:
            out.append(html.escape(tok))
    return "".join(out)


def _state_spans(label):
    out, lowered = [], False
    for text, role in label_segments(label):
        attrs = ' class="it"' if role == "id" else ""
        if role == "sub":
            attrs, lowered = ' font-size="70%" dy="5"', True
        elif lowered:
            attrs += ' dy="-5"'
            lowered = False
        out.append(f"<tspan{attrs}>{html.escape(text)}</tspan>")
    return "".join(out)


def _visual_len(label):
    return sum(len(t) * (0.65 if role == "sub" else 1.0) for t, role in label_segments(label))


def _text(x, y, lines, anchor="middle", valign="center"):
    k = len(lines)
    y0 = {"up": y - (k - 1) * LINE, "down": y}.get(valign, y - (k - 1) * LINE / 2)
    style = "" if anchor == "middle" else f' text-anchor="{anchor}" style="text-anchor:{anchor}"'
    spans = "".join(f'<tspan x="{x:.1f}" y="{y0 + i * LINE:.1f}">{_math_spans(line)}</tspan>' for i, line in enumerate(lines))
    return f'  <text class="lbl"{style}>{spans}</text>'


def render(m):
    """Return the SVG string; positions must already be set (layout.apply)."""
    radius = {}
    for q in m.states:
        radius[q] = max(24, 9 + 5.2 * _visual_len(m.label(q)))
    R = max(radius.values()) if radius else 24
    for q in m.states:
        radius[q] = R if _visual_len(m.label(q)) <= 3 else radius[q]

    # TM option "hide_reject": leave q_rej and the moves into it out of the drawing (they stay in δ)
    hidden = {m.reject_state} if m.kind == "tm" and getattr(m, "hide_reject", False) and m.mode == "decide" else set()
    pts = [p for q, p in m.pos.items() if q not in hidden] or [(0, 0)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    edges = [e for e in m.edges() if e[0] not in hidden and e[1] not in hidden]
    n_lines = max([len(lines) for _, _, lines in edges] + [1])
    pad_y = R + 34 + LINE * n_lines
    pad_x = R + 24
    minx, maxx, miny, maxy = min(xs) - pad_x - 34, max(xs) + pad_x, min(ys) - pad_y, max(ys) + pad_y
    # make room for every self-loop and its label on the side it is drawn
    cy0 = (min(ys) + max(ys)) / 2
    for a, b, lines in edges:
        if a != b or a not in m.pos:
            continue
        x, y = m.pos[a]
        side = m.edge_style.get((a, a), {}).get("loop") or ("top" if y <= cy0 else "bottom")
        text_w = 8.6 * max(len(line) for line in lines)
        reach = R + 50 + LINE * len(lines) + 8
        if side == "top":
            miny = min(miny, y - reach)
        elif side == "bottom":
            maxy = max(maxy, y + reach)
        elif side == "left":
            minx = min(minx, x - R - 50 - text_w - 10)
        else:
            maxx = max(maxx, x + R + 50 + text_w + 10)
        if side in ("top", "bottom"):
            minx, maxx = min(minx, x - text_w / 2 - 10), max(maxx, x + text_w / 2 + 10)
    if m.size:
        maxx, maxy = max(maxx, minx + m.size[0]), max(maxy, miny + m.size[1])
    box = [minx, miny, maxx, maxy]
    cx_all, cy_all = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2

    def extend(x, y, dx=0, dy=0):
        box[0], box[1] = min(box[0], x - dx), min(box[1], y - dy)
        box[2], box[3] = max(box[2], x + dx), max(box[3], y + dy)

    out = []
    pairs = {(a, b) for a, b, _ in edges}
    loop_side = {a: m.edge_style.get((a, a), {}).get("loop") or ("top" if m.pos[a][1] <= cy_all else "bottom")
                 for a, b, _ in edges if a == b and a in m.pos}
    for a, b, lines in edges:
        if a not in m.pos or b not in m.pos:
            continue
        style = m.edge_style.get((a, b), {})
        (x1, y1), (x2, y2) = m.pos[a], m.pos[b]
        ra, rb = radius[a], radius[b]

        if a == b:
            loop = style.get("loop")
            if not loop:  # face away from the centre of the drawing
                loop = "top" if y1 <= cy_all else "bottom"
            d = {"top": (0, -1), "bottom": (0, 1), "left": (-1, 0), "right": (1, 0)}[loop]
            px, py = -d[1], d[0]
            s1 = (x1 + d[0] * ra + px * 11, y1 + d[1] * ra + py * 11)
            s2 = (x1 + d[0] * ra - px * 11, y1 + d[1] * ra - py * 11)
            c1 = (s1[0] + d[0] * 44 + px * 18, s1[1] + d[1] * 44 + py * 18)
            c2 = (s2[0] + d[0] * 44 - px * 18, s2[1] + d[1] * 44 - py * 18)
            out.append(f'  <path class="edge" marker-end="url(#arrow)" d="M{s1[0]:.1f},{s1[1]:.1f} C{c1[0]:.1f},{c1[1]:.1f} '
                       f'{c2[0]:.1f},{c2[1]:.1f} {s2[0]:.1f},{s2[1]:.1f}"/>')
            tip = 50
            if loop == "top":
                out.append(_text(x1, y1 - ra - tip, lines, valign="up"))
            elif loop == "bottom":
                out.append(_text(x1, y1 + ra + tip, lines, valign="down"))
            elif loop == "left":
                out.append(_text(x1 - ra - tip + 6, y1, lines, anchor="end"))
            else:
                out.append(_text(x1 + ra + tip - 6, y1, lines, anchor="start"))
            continue

        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy) or 1
        ux, uy = dx / dist, dy / dist
        nx, ny = -uy, ux
        curve = style.get("curve")
        if curve is None:
            curve = 0
            if (b, a) in pairs:
                curve = 26
            else:
                for q, (ox, oy) in m.pos.items():
                    if q in (a, b) or q in hidden:
                        continue
                    proj = (ox - x1) * ux + (oy - y1) * uy
                    if 10 < proj < dist - 10 and abs((ox - x1) * nx + (oy - y1) * ny) < radius[q] + 16:
                        curve = 0.28 * dist
                        # bend away from the drawing's centre ...
                        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
                        if (mx + nx * curve - cx_all) ** 2 + (my + ny * curve - cy_all) ** 2 < (mx - cx_all) ** 2 + (my - cy_all) ** 2:
                            curve = -curve
                        # ... unless the obstructing state's self-loop sits on that side
                        side = loop_side.get(q)
                        if side:
                            lx_, ly_ = {"top": (0, -1), "bottom": (0, 1), "left": (-1, 0), "right": (1, 0)}[side]
                            if (nx * lx_ + ny * ly_) * curve > 0:
                                curve = -curve
                        break
        elif 0 < abs(curve) <= 1:
            curve *= dist

        extra = (len(lines) - 1) * LINE / 2
        if curve == 0:
            p1 = (x1 + ux * ra, y1 + uy * ra)
            p2 = (x2 - ux * (rb + 1.5), y2 - uy * (rb + 1.5))
            # default: label above a horizontal edge, right of a vertical one
            off = style.get("label_offset", 14 * (1 if ny < -0.01 or (abs(ny) <= 0.01 and nx > 0) else -1))
            off += extra if off >= 0 else -extra
            lx, ly = (p1[0] + p2[0]) / 2 + nx * off, (p1[1] + p2[1]) / 2 + ny * off
            out.append(f'  <path class="edge" marker-end="url(#arrow)" d="M{p1[0]:.1f},{p1[1]:.1f} L{p2[0]:.1f},{p2[1]:.1f}"/>')
        else:
            cx, cy = (x1 + x2) / 2 + nx * curve, (y1 + y2) / 2 + ny * curve
            a1, a2 = math.atan2(cy - y1, cx - x1), math.atan2(cy - y2, cx - x2)
            p1 = (x1 + math.cos(a1) * ra, y1 + math.sin(a1) * ra)
            p2 = (x2 + math.cos(a2) * (rb + 1.5), y2 + math.sin(a2) * (rb + 1.5))
            mx, my = 0.25 * p1[0] + 0.5 * cx + 0.25 * p2[0], 0.25 * p1[1] + 0.5 * cy + 0.25 * p2[1]
            sign = 1 if curve >= 0 else -1
            off = style.get("label_offset", 13) + extra
            lx, ly = mx + nx * sign * off, my + ny * sign * off
            extend(mx, my, 8, 8)
            extend(lx, ly, 4.5 * max(len(t) for t in lines) + 8, LINE * len(lines) / 2 + 8)
            out.append(f'  <path class="edge" marker-end="url(#arrow)" d="M{p1[0]:.1f},{p1[1]:.1f} Q{cx:.1f},{cy:.1f} {p2[0]:.1f},{p2[1]:.1f}"/>')
        out.append(_text(lx, ly, lines))

    for q in m.states:
        if q not in m.pos or q in hidden:
            continue
        x, y = m.pos[q]
        r = radius[q]
        out.append(f'  <g class="node" id="node-{dom_id(q)}" data-state="{html.escape(q)}">')
        if q == m.start:
            out.append(f'    <path class="edge" marker-end="url(#arrow)" d="M{x - r - 38:.1f},{y:.1f} L{x - r - 1.5:.1f},{y:.1f}"/>')
        out.append(f'    <circle class="st" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}"/>')
        if q in m.accept and not (m.kind == "tm" and m.mode == "decide"):
            out.append(f'    <circle class="st-in" cx="{x:.1f}" cy="{y:.1f}" r="{r - 4.5:.1f}"/>')
        out.append(f'    <text class="st-lbl" x="{x:.1f}" y="{y:.1f}">{_state_spans(m.label(q))}</text>')
        out.append("  </g>")
    minx, miny, maxx, maxy = box
    w, h = maxx - minx, maxy - miny
    head = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{minx:.0f} {miny:.0f} {w:.0f} {h:.0f}" '
            f'width="{w:.0f}" height="{h:.0f}" style="max-width:{1.45 * w:.0f}px" class="diagram" role="img" aria-label="{html.escape(m.kind_name)} state diagram">',
            "<defs>",
            '<marker id="arrow" viewBox="0 0 12 10" refX="11" refY="5" markerWidth="9" markerHeight="7.5" orient="auto-start-reverse">'
            '<path d="M0,0.8 L12,5 L0,9.2 L3.2,5 z" fill="var(--ink, #ebe7de)"/></marker>',
            f"<style>{STYLE}</style>", "</defs>",
            f'<rect class="bg" x="{minx:.0f}" y="{miny:.0f}" width="{w:.0f}" height="{h:.0f}"/>']
    return "\n".join(head + out + ["</svg>"])
