"""Assemble standalone HTML pages and the Markdown report printed by toc.py."""

import html
import json
import os

from . import diagram
from .machine import EPS, stack_word, word_tex
from .simulate import js_data, trace

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def asset(name):
    with open(os.path.join(ASSETS, name), encoding="utf-8") as f:
        return f.read()


TEX_PLAIN = [(r"\\emptyset", "∅"), (r"\\varepsilon", "ε"), (r"\\vdash", "⊢"), (r"\\Rightarrow", "⇒"), (r"\\longmapsto", "⟼"), (r"\\mapsto", "↦"), (r"\\longrightarrow", "⟶"), (r"\\to", "→"),
             (r"\\in", "∈"), (r"\\mid", "|"), (r"\\delta", "δ"), (r"\\Sigma", "Σ"), (r"\\Gamma", "Γ"), (r"\\beta", "β"),
             (r"\\gamma", "γ"), (r"\\ge", "≥"), (r"\\le", "≤"), (r"\\cup", "∪"), (r"\\cap", "∩"), (r"\\neq", "≠"),
             (r"\\mathcal ?\{?V\}?", "V"), (r"\\mathcal ?\{?L\}?", "L"), (r"\\quad", "   "), (r"\\dots", "…"),
             (r"\\bot", "⊥"), (r"\\[,;! ]", " "), (r"\\\{", "\x01"), (r"\\\}", "\x02"), (r"\\\$", "$"), (r"\\#", "#"),
             (r"\\%", "%"), (r"\\_", "_"), (r"&", ""), (r"\\\\", "; ")]


def tex_plain(tex):
    """Readable plain text for a TeX snippet (shown when KaTeX cannot load)."""
    import re
    s = re.sub(r"\\begin\{aligned\}|\\end\{aligned\}", "", tex)
    s = re.sub(r"\\(?:mathtt|mathit|text|mathrm|mathbf)\{([^{}]*)\}", r"\1", s)
    for name, ch in (("alpha", "α"), ("beta", "β"), ("gamma", "γ"), ("delta", "δ"), ("sigma", "σ"), ("omega", "ω"),
                     ("phi", "φ"), ("Sigma", "Σ"), ("Gamma", "Γ"), ("ldots", "…"), ("cdots", "⋯"), ("times", "×"),
                     ("setminus", "∖"), ("notin", "∉"), ("overline", "")):
        s = s.replace("\\" + name, ch)
    for pat, rep in TEX_PLAIN:
        s = re.sub(pat, rep, s)
    s = re.sub(r"\\underline\{([^{}]*)\}", lambda mt: "".join(c + "\u0332" for c in mt.group(1)), s)
    s = re.sub(r"\\xrightarrow\{([^{}]*)\}", r" —\1→ ", s)
    s = re.sub(r"\\(?:tilde|widetilde)\{?(.)\}?", lambda mt: mt.group(1) + "\u0303", s)
    s = re.sub(r"_\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\^\{([^{}]*)\}", r"^\1", s)
    s = s.replace("{*}", "*").replace("{", "").replace("}", "").replace("\x01", "{").replace("\x02", "}")
    return re.sub(r"\s+", " ", s).strip()


def m_(tex, plain=None, display=False):
    """Math element typeset by KaTeX in the browser; plain-text fallback when offline."""
    cls = ' class="display"' if display else ""
    return f'<span{cls} data-tex="{html.escape(tex)}">{html.escape(plain if plain is not None else tex_plain(tex))}</span>'


def fill(template, **parts):
    for key, value in parts.items():
        template = template.replace("{{" + key + "}}", value)
    return template


def build_page(title, kicker, language_tex, body, spec=None, prose=""):
    lang = f'<div class="lang">{m_(language_tex, display=True)}</div>' if language_tex else ""
    if prose:
        lang += f'<p class="lede">{html.escape(prose)}</p>'
    return fill(asset("page.html"), TITLE=html.escape(title), KICKER=html.escape(kicker), LANGUAGE=lang,
                CSS=asset("page.css"), BODY=body,
                SPEC=json.dumps(spec or {}, ensure_ascii=False).replace("</", "<\\/"),
                SIM=asset("sim.js") if spec else "", UI=asset("ui.js"))


# -----------------------------------------------------------------------------
# Formal definition pieces (shared by HTML and Markdown)
# -----------------------------------------------------------------------------
def _set(items):
    return r"\{" + ", ".join(items) + r"\}" if items else r"\emptyset"


def tuple_parts(m):
    """(head, components) so long state sets can wrap on the page."""
    full = tuple_tex(m)
    head, _, rest = full.partition(r",\quad ")
    return head, rest


def tuple_tex(m):
    Q = _set([m.tex(q) for q in m.states])
    S = _set([word_tex(a) for a in m.alphabet])
    F = _set([m.tex(q) for q in m.states if q in m.accept])
    if m.kind == "tm":
        G = _set([word_tex(g) for g in m.tape_alphabet])
        H = _set([m.tex(q) for q in m.states if q in m.halting])
        return (rf"M = (Q, \Sigma, \Gamma, \delta, {m.tex(m.start)}, H),\quad Q = {Q},\ \Sigma = {S},\ "
                rf"\Gamma = {G},\ H = {H}")
    if m.kind == "pda":
        G = _set([word_tex(g) for g in m.stack_alphabet])
        return (rf"P = (Q, \Sigma, \Gamma, \delta, s, F),\quad Q = {Q},\ \Sigma = {S},\ \Gamma = {G},\ "
                rf"s = {m.tex(m.start)},\ F = {F}")
    return rf"M = (Q, \Sigma, \delta, s, F),\quad Q = {Q},\ \Sigma = {S},\ s = {m.tex(m.start)},\ F = {F}"


def tm_convention_text(m):
    start = ("(q₀, #̲ω): the head starts on the leftmost square" if m.mode == "decide"
             else "(q₀, #ω#̲): the head starts on the blank just after ω")
    end = ("it accepts or rejects by entering q_acc or q_rej" if m.mode == "decide"
           else "on halting with tape #y#̲ the output is y")
    return f"Start configuration {start}; {end}. A left move on the leftmost square stays put."


def acceptance_text(m):
    return {"final_and_empty": "accepts when the input is consumed in a state of F with an empty stack (lecture convention)",
            "final_state": "accepts when the input is consumed in a state of F (any stack)",
            "empty_stack": "accepts when the input is consumed with an empty stack"}[m.acceptance]


def table_rows(m):
    """(header cells, rows) as TeX strings; first cell of each row is the state with →/∗ marks."""
    if m.kind == "tm":
        header = [r"\delta"] + [word_tex(g) for g in m.tape_alphabet]
        rows = []
        for q in sorted(m.states, key=lambda q: q in m.halting):
            mark = r"\to " if q == m.start else ""
            if q in m.halting:
                rows.append([mark + m.tex(q)] + [r"\text{halt}"] * len(m.tape_alphabet))
                continue
            cells = []
            for g in m.tape_alphabet:
                t = m.tm.get((q, g))
                cells.append(rf"({m.tex(t[2])}, {word_tex(t[0])}, {t[1]})" if t else r"\text{—}")
            rows.append([mark + m.tex(q)] + cells)
        return header, rows
    if m.kind == "pda":
        header = [r"\text{argument}", r"\text{contains}"]
        rows = []
        for r in m.rules:
            read = word_tex(r["read"]) if r["read"] else r"\varepsilon"
            arg = rf"\delta({m.tex(r['from'])}, {read}, {word_tex(stack_word(r['pop']))})"
            rows.append([arg, rf"({m.tex(r['to'])}, {word_tex(stack_word(r['push']))})"])
        return header, rows
    symbols = list(m.alphabet) + ([EPS] if m.kind == "nfa" and m.has_epsilon else [])
    header = [r"\delta"] + [r"\varepsilon" if a == EPS else word_tex(a) for a in symbols]
    rows = []
    for q in m.states:
        mark = (r"\to " if q == m.start else "") + ("{*}" if q in m.accept else "")
        cells = []
        for a in symbols:
            t = m.delta.get((q, a), [])
            if m.kind == "dfa":
                cells.append(m.tex(t[0]) if t else r"\text{—}")
            else:
                cells.append(_set([m.tex(x) for x in m.states if x in t]))
        rows.append([mark + m.tex(q)] + cells)
    return header, rows


# -----------------------------------------------------------------------------
# Machine page
# -----------------------------------------------------------------------------
def machine_page(m, sample):
    svg = diagram.render(m)
    start_tex = m.tex(m.start)
    caption = ("State diagram. Double circles mark accepting states; the free arrow marks the start state "
               f"{m_(start_tex, m.label(m.start))}.")
    if m.kind == "tm":
        keep, write, dollar = m_(r"a, b \to R", "a, b → R"), m_(r"a \to \$, R", "a → $, R"), m_(r"\$", "$")
        start_m = m_(start_tex, m.label(m.start))
        halting = "; halting states are drawn with a double circle. " if m.mode == "compute" else ". "
        caption = (f"State diagram. The free arrow marks the start state {start_m}{halting}"
                   f"A label {keep} moves right without changing the symbol; {write} writes {dollar} and then moves.")
        if getattr(m, "hide_reject", False) and m.mode == "decide":
            rej = m_(m.tex(m.reject_state), m.label(m.reject_state))
            caption += f" Moves into {rej} are not drawn: every pair without an edge goes to {rej} (see the δ-table)."
    if m.kind == "pda":
        lab, a, beta, gamma = m_(r"a, \beta \to \gamma", "a, β → γ"), m_("a"), m_(r"\beta", "β"), m_(r"\gamma", "γ")
        caption += f" An edge label {lab} reads {a}, pops {beta}, and pushes {gamma} (strings written top first)."
    body = [f'<figure><div class="canvas">{svg}</div><figcaption><b>Figure 1.</b> {caption}</figcaption></figure>']

    kind_hint = {"dfa": "the unique run", "nfa": "the set of active states after each symbol (ε-closures included)",
                 "pda": "every reachable configuration (state, unread input, stack) and, on acceptance, one witness computation",
                 "tm": "one configuration per move, with the head's square underlined; Step makes one move"}[m.kind]
    body.append(f"""<section><h2>Run the machine</h2>
<p class="muted">Type a string and press Enter. The trace shows {kind_hint}.</p>
<div class="console">
  <div class="inputrow">
    <label for="word">w =</label>
    <input id="word" type="text" value="{html.escape(sample)}" spellcheck="false" autocomplete="off" placeholder="empty = ε">
    <div class="controls">
      <button id="reset" type="button">Reset</button><button id="back" type="button">Back</button>
      <button id="step" type="button" class="primary">Step</button><button id="play" type="button">Run</button>
    </div>
    <div class="keys"><kbd>Enter</kbd> load · <kbd>→</kbd> step · <kbd>←</kbd> back · <kbd>Space</kbd> run · <kbd>R</kbd> reset</div>
  </div>
  <div class="tape" id="tape" aria-label="input tape"></div>
  <ol class="trace" id="trace"></ol>
  <div class="verdict" id="verdict"></div>
</div></section>""")

    header, rows = table_rows(m)
    thead = "".join(f"<th>{m_(h)}</th>" for h in header)
    tbody = "".join("<tr>" + f"<th>{m_(r[0])}</th>" + "".join(f"<td>{m_(c)}</td>" for c in r[1:]) + "</tr>" for r in rows)
    legend = ("Rows marked → start, ∗ accept." if m.kind not in ("pda", "tm")
              else f"The machine {acceptance_text(m)}. Empty entries of δ are ∅ and omitted." if m.kind == "pda"
              else "Entry (q′, σ′, Y) means: enter q′, write σ′, move Y. — marks an undefined pair. " + tm_convention_text(m))
    body.append(f"""<section><h2>Formal definition</h2>
<div class="tuple">{m_(tuple_parts(m)[0], display=True)}<p class="components">where {m_(tuple_parts(m)[1])}.</p></div>
<div class="tablewrap"><table class="delta"><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table></div>
<p class="legend">{legend}</p></section>""")

    if m.notes:
        items = "".join(f"<dt>{m_(m.tex(q), m.label(q))}</dt><dd>{html.escape(m.notes[q])}</dd>" for q in m.states if q in m.notes)
        body.append(f'<section><h2>What each state means</h2><dl class="notes">{items}</dl></section>')

    title = m.title or m.kind_name
    return build_page(title, m.kind_name, m.language, "\n".join(body), js_data(m), m.description)


# -----------------------------------------------------------------------------
# Markdown report
# -----------------------------------------------------------------------------
def markdown(m, words, files):
    out = [f"**{m.kind_name}** — ${tuple_tex(m)}$", ""]
    if m.kind == "pda":
        out += [f"Acceptance: the machine {acceptance_text(m)}.", ""]
    if m.kind == "tm":
        out += [tm_convention_text(m), ""]
    header, rows = table_rows(m)
    out.append("| " + " | ".join(f"${h}$" for h in header) + " |")
    out.append("|" + "---|" * len(header))
    for r in rows:
        out.append("| " + " | ".join(f"${c}$" for c in r) + " |")
    if m.kind not in ("pda", "tm"):
        out.append("")
        out.append("(→ start, * accepting" + (", empty set = no move" if m.kind == "nfa" else "") + ")")
    if words:
        out += ["", "Traces:"]
        for w in words:
            t = trace(m, w)
            body = f"${t['tex']}$ — " if t["tex"] else ""
            out.append(f"- $w = {word_tex(w)}$: {body}{t['note']}")
    if files:
        out += ["", "Files: " + ", ".join(files)]
    return "\n".join(out)


# -----------------------------------------------------------------------------
# Grammar pages: derivations and parse trees
# -----------------------------------------------------------------------------
def symbol_tex(g, x):
    from .machine import label_tex
    if x == EPS:
        return r"\varepsilon"
    return label_tex(x) if g.is_var(x) else word_tex(x)


def form_tex(g, symbols):
    return " ".join(symbol_tex(g, x) for x in symbols) if symbols else r"\varepsilon"


def derivation_forms(g, tree):
    """Sentential forms (as symbol lists) of the leftmost derivation that builds `tree`."""
    form, forms = [tree], [[tree[0]]]
    while True:
        k = next((i for i, n in enumerate(form) if g.is_var(n[0]) and n[1] is not None), None)
        if k is None:
            return forms
        form = form[:k] + [c for c in form[k][1] if c[0] != EPS] + form[k + 1:]
        forms.append([n[0] for n in form])


def derivation_tex(g, tree):
    return r" \Rightarrow ".join(form_tex(g, f) for f in derivation_forms(g, tree))


def grammar_rules_tex(g):
    lines = []
    for v in g.variables:
        alts = g.by_lhs.get(v, [])
        if alts:
            lines.append(symbol_tex(g, v) + r" &\to " + r" \mid ".join(form_tex(g, r) for r in alts))
    return r"\begin{aligned}" + r" \\ ".join(lines) + r"\end{aligned}"


def tree_svg(g, tree):
    from .diagram import MAIN_FONT, MATH_FONT, _state_spans
    pos, leaves, depth_max = {}, [0], [0]

    def place(node, depth, path):
        depth_max[0] = max(depth_max[0], depth)
        if node[1] is None:
            x = leaves[0] * 44
            leaves[0] += 1
        else:
            xs = [place(c, depth + 1, path + (i,)) for i, c in enumerate(node[1])]
            x = (xs[0] + xs[-1]) / 2
        pos[path] = (x, depth * 64)
        return x

    place(tree, 0, ())
    pad = 30
    w, h = (leaves[0] - 1) * 44 + 2 * pad, depth_max[0] * 64 + 2 * pad
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-pad} {-pad} {w} {h}" width="{w}" height="{h}" style="max-width:{1.15 * w:.0f}px" class="tree" role="img" aria-label="parse tree">',
           f'<style>.e{{stroke:var(--faint,#5c5a55);stroke-width:1.1}} text{{font-family:{MAIN_FONT};font-size:19px;text-anchor:middle;dominant-baseline:central}}'
           f'.v{{fill:var(--ink,#ebe7de)}} .t{{fill:var(--accent,#e3b341);font-family:"JetBrains Mono",monospace;font-size:17px}}'
           f'.z{{fill:var(--muted,#8d8a82);font-style:italic}} .it{{font-family:{MATH_FONT};font-style:italic}}</style>']

    def draw(node, path):
        x, y = pos[path]
        if node[1] is not None:
            for i, c in enumerate(node[1]):
                cx, cy = pos[path + (i,)]
                out.append(f'<line class="e" x1="{x:.1f}" y1="{y + 13:.1f}" x2="{cx:.1f}" y2="{cy - 13:.1f}"/>')
                draw(c, path + (i,))
        if node[0] == EPS:
            out.append(f'<text class="z" x="{x:.1f}" y="{y:.1f}">ε</text>')
        elif g.is_var(node[0]):
            out.append(f'<text class="v" x="{x:.1f}" y="{y:.1f}">{_state_spans(node[0])}</text>')
        else:
            out.append(f'<text class="t" x="{x:.1f}" y="{y:.1f}">{html.escape(node[0])}</text>')

    draw(tree, ())
    out.append("</svg>")
    return "\n".join(out)


def grammar_page(g, word, trees, count):
    import math
    shown = "infinitely many (a derivation cycle can be repeated)" if count == math.inf else str(count)
    verdict = ("two distinct parse trees for the same string: the grammar is <strong>ambiguous</strong>."
               if len(trees) >= 2 else "a unique parse tree for this string.")
    head_tex = (rf"G = (\mathcal V, \Sigma, R, {symbol_tex(g, g.start)}),\quad \mathcal V = "
                + _set([symbol_tex(g, v) for v in g.variables]) + r",\ \Sigma = " + _set([word_tex(t) for t in g.terminals]))
    head_m = m_(head_tex, display=True)
    rules_m = m_(grammar_rules_tex(g), "; ".join(g.rules_text()), display=True)
    word_m = m_(word_tex(word), word or "ε")
    body = [f"""<section><h2>Grammar</h2>
<div class="tuple">{head_m}</div>
<div class="tuple">{rules_m}</div>
<p class="muted">String {word_m}: parse trees = {shown}; shown below, {verdict}</p></section>"""]
    for k, t in enumerate(trees, 1):
        body.append(f"""<section><h2>Parse tree {k}</h2>
<p class="derivation">{m_(derivation_tex(g, t))}</p>
<figure><div class="canvas">{tree_svg(g, t)}</div>
<figcaption><b>Figure {k}.</b> Leftmost derivation above; the yield, read left to right with ε removed, is {m_(word_tex(word), word or "ε")}.</figcaption></figure></section>""")
    return build_page(f"Parse trees for {word or 'ε'}", "Context-free grammar", "", "\n".join(body))
