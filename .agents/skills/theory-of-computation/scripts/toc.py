#!/usr/bin/env python3
"""
toc.py — one command line for automata and grammars (Python standard library only).

Machines (DFA / NFA / ε-NFA / PDA / Turing machine spec in JSON):
  render SPEC [--trace W ...]   validate, run the spec's tests, write SPEC-dir/<name>.html + .svg,
                                and print a Markdown report (tuple, δ-table, traces) ready to paste
  trace  SPEC W [W ...]         print configuration traces only (no files)

Grammars (text "S -> 0S1 | ε" per line, or --text "S -> aSb | ε; ...", or JSON):
  check      validate, classify, flag useless variables / cycles, list short strings
  generate   list L(G) up to --max-len
  derive     leftmost derivation(s) + parse tree page for --input
  ambiguity  shortest string with two parse trees (search up to --max-len)
  compare    L(G) vs --predicate "python expr in w" | --spec machine.json | --grammar2 file
  cfg-to-pda Theorem 1.5.3 (writes a renderable PDA spec)
  cfg-to-nfa Lemma 1.2.3   (right-regular grammar → NFA spec)
  fa-to-cfg  Lemma 1.2.2   (DFA/NFA spec → right-regular grammar)

Proof support:
  pump       check a pumping-lemma witness against every decomposition for one k
             (--cfl for the CFL lemma uvxyz; default is the regular lemma xyz)

Exit codes: 0 ok · 1 a check found a problem (mismatch, ambiguity, non-member) · 2 invalid input.
"""

import argparse
import itertools
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from toclib import grammar as G  # noqa: E402
from toclib import layout, page  # noqa: E402
from toclib.machine import EPS, SpecError, is_eps, load, validate  # noqa: E402
from toclib.simulate import accepts, failing_tests, pick_trace_words, trace  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


def fail(msg, code=2):
    print(msg, file=sys.stderr)
    return code


def load_machine(path, check=True):
    try:
        m = load(path)
    except (OSError, SpecError) as e:
        raise SystemExit(fail(f"Cannot load {path}: {e}"))
    if check:
        problems = validate(m)
        if problems:
            raise SystemExit(fail(f"{path} is invalid:\n" + "\n".join(f"  - {p}" for p in problems)))
        bad = failing_tests(m)
        if bad:
            lines = [f"  - '{w or EPS}': expected {exp}, got {got}" for w, exp, got in bad[:12]]
            raise SystemExit(fail(f"{path}: {len(bad)} test(s) disagree with the machine:\n" + "\n".join(lines)))
    return m


def write(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return os.path.abspath(path)


# -----------------------------------------------------------------------------
# Machine commands
# -----------------------------------------------------------------------------
def cmd_render(a):
    m = load_machine(a.spec, check=not a.no_validate)
    layout.apply(m, a.layout)
    out_dir = a.out or os.path.dirname(os.path.abspath(a.spec))
    words = [("" if is_eps(w) else w) for w in a.trace] if a.trace else pick_trace_words(m)
    sample = m.sample_input if m.sample_input is not None else (words[0] if words else "")
    files = [write(os.path.join(out_dir, m.name + ".html"), page.machine_page(m, sample))]
    if not a.no_svg:
        from toclib import diagram
        files.append(write(os.path.join(out_dir, m.name + ".svg"), diagram.render(m)))
    print(page.markdown(m, words, files))
    n = len(m.tests) + len(m.loop_tests) + len(m.output_tests) + len(getattr(m, 'config_tests', {}))
    if n:
        print(f"\nChecked {n} tests: all agree.", file=sys.stderr)
    for w in m.warnings:
        print(f"Warning: {w}", file=sys.stderr)
    return 0


def cmd_trace(a):
    m = load_machine(a.spec, check=False)
    problems = validate(m)
    if problems:
        return fail("Invalid spec:\n" + "\n".join(f"  - {p}" for p in problems))
    for w in a.words:
        w = "" if is_eps(w) else w
        t = trace(m, w)
        print(f"{w or EPS}: {t['text'] or ''}{' — ' if t['text'] else ''}{t['note']}")
    for w in m.warnings:
        print(f"Warning: {w}", file=sys.stderr)
    return 0


# -----------------------------------------------------------------------------
# Grammar commands
# -----------------------------------------------------------------------------
def load_grammar(a):
    try:
        return G.load_grammar(a.grammar, a.text)
    except (OSError, G.GrammarError, json.JSONDecodeError, KeyError, IndexError) as e:
        raise SystemExit(fail(f"Invalid grammar: {e}"))


def cmd_check(a):
    g = load_grammar(a)
    print(g.quadruple())
    for line in g.rules_text():
        print("  " + line)
    print(f"Class: {g.classify()}")
    unprod = set(g.variables) - g.productive()
    unreach = set(g.variables) - g.reachable()
    if unprod:
        print(f"Warning: unproductive variables (derive no terminal string): {sorted(unprod)}")
    if unreach:
        print(f"Warning: unreachable variables: {sorted(unreach)}")
    cyc = g.cyclic_variables()
    if cyc:
        print(f"Warning: derivation cycles A ⇒+ A for {sorted(cyc)} — strings through them have infinitely many parse trees")
    if g.start not in g.productive():
        print("Note: L(G) = ∅")
    failed = [tc for tc in g.test_cases if G.Parser(g, tc["input"]).accepts() != tc["expected"]]
    for tc in failed:
        print(f"FAIL '{tc['input'] or EPS}': expected {'∈' if tc['expected'] else '∉'} L(G)")
    if g.test_cases:
        print(f"test_cases: {len(g.test_cases) - len(failed)}/{len(g.test_cases)} agree")
    words = sorted(G.generate(g, a.max_len), key=lambda w: (len(w), w))
    print(f"Strings of length ≤ {a.max_len} ({len(words)}): " + ", ".join(w or EPS for w in words[:40]) + (" …" if len(words) > 40 else ""))
    return 1 if failed else 0


def cmd_generate(a):
    g = load_grammar(a)
    for w in sorted(G.generate(g, a.max_len), key=lambda w: (len(w), w)):
        print(w or EPS)
    return 0


def _tree_report(g, w, trees, count, out):
    shown = "infinitely many (derivation cycle)" if count == math.inf else count
    print(f"'{w or EPS}' ∈ L(G); parse trees: {shown}")
    for k, t in enumerate(trees, 1):
        print(f"Leftmost derivation {k}: " + " ⇒ ".join(G.leftmost_derivation(g, t)))
        print(f"  TeX: {page.derivation_tex(g, t)}")
    if out:
        print("File: " + write(out, page.grammar_page(g, w, trees, count)))


def cmd_derive(a):
    g = load_grammar(a)
    w = "" if is_eps(a.input) else a.input
    p = G.Parser(g, w)
    if not p.accepts():
        print(f"'{w or EPS}' ∉ L(G): no derivation from {g.start}")
        return 1
    _tree_report(g, w, p.trees(limit=max(1, a.trees)), p.count(), a.out)
    return 0


def cmd_ambiguity(a):
    g = load_grammar(a)
    for w in sorted(G.generate(g, a.max_len), key=lambda w: (len(w), w)):
        p = G.Parser(g, w)
        c = p.count()
        if c >= 2:
            print("Ambiguous.")
            _tree_report(g, w, p.trees(limit=2), c, a.out)
            return 1
    print(f"No ambiguous string of length ≤ {a.max_len} (evidence, not a proof of unambiguity).")
    return 0


def cmd_compare(a):
    g = load_grammar(a)
    lang = G.generate(g, a.max_len)
    sigma = set(g.terminals) | set(a.alphabet or "")
    if a.spec:
        m = load_machine(a.spec, check=False)
        other, label = (lambda w: accepts(m, w)), a.spec
        sigma |= set(m.alphabet)
    elif a.grammar2:
        g2 = G.load_grammar(a.grammar2)
        lang2 = G.generate(g2, a.max_len)
        other, label = (lambda w: w in lang2), a.grammar2
        sigma |= set(g2.terminals)
    else:
        other, label = eval(f"lambda w: ({a.predicate})"), f"predicate {a.predicate}"  # local, user-written check
    bad, total = [], 0
    for n in range(a.max_len + 1):
        for t in itertools.product(sorted(sigma), repeat=n):
            w = "".join(t)
            total += 1
            if (w in lang) != bool(other(w)):
                bad.append((w, w in lang))
    if not bad:
        print(f"L(G) agrees with {label} on all {total} strings over {{{', '.join(sorted(sigma))}}} of length ≤ {a.max_len}"
              " (finite evidence, not a proof).")
        return 0
    print(f"{len(bad)} disagreement(s) with {label}, shortest first:")
    for w, in_g in bad[:12]:
        print(f"  '{w or EPS}': grammar {'generates' if in_g else 'does not generate'} it, the other side "
              f"{'rejects' if in_g else 'accepts'} it")
    return 1


def cmd_cfg_to_pda(a):
    spec = G.to_pda(load_grammar(a), a.test_len)
    print("Wrote " + write(a.out, json.dumps(spec, ensure_ascii=False, indent=1)))
    print(f"Render it: python {os.path.relpath(__file__)} render {a.out}")
    return 0


def cmd_cfg_to_nfa(a):
    try:
        spec = G.to_nfa(load_grammar(a), a.test_len)
    except G.GrammarError as e:
        return fail(f"Cannot convert: {e}")
    print("Wrote " + write(a.out, json.dumps(spec, ensure_ascii=False, indent=1)))
    return 0


def cmd_fa_to_cfg(a):
    m = load_machine(a.spec, check=False)
    if m.kind == "pda":
        return fail("fa-to-cfg needs a DFA or NFA spec")
    g = G.from_fa(m)
    print(g.quadruple())
    print("\n".join(line.replace("→", "->") for line in g.rules_text()))
    if a.out:
        rules = {v: [list(r) or [EPS] for r in g.by_lhs[v]] for v in g.variables if g.by_lhs[v]}
        print("Wrote " + write(a.out, json.dumps({"name": g.name, "start": g.start, "variables": g.variables,
                                                  "terminals": g.terminals, "rules": rules}, ensure_ascii=False, indent=1)))
    return 0


def cmd_pump(a):
    """Adversary check for a pumping-lemma witness at one fixed pumping length k."""
    pred = eval(f"lambda w: ({a.predicate})")  # local, user-written language definition
    w, k = a.word, a.k
    if not pred(w):
        return fail(f"'{w}' is not in L, so it cannot be a pumping witness", 1)
    if len(w) < k:
        return fail(f"|w| = {len(w)} < k = {k}: the lemma says nothing about w", 1)
    pumps = [int(i) for i in a.i.split(",")]
    survivors, checked = [], 0
    n = len(w)
    if a.cfl:   # w = u v x y z, |vxy| <= k, vy != ε
        for s in range(n + 1):
            for lv in range(0, min(k, n - s) + 1):
                for lx in range(0, min(k - lv, n - s - lv) + 1):
                    for ly in range(0, min(k - lv - lx, n - s - lv - lx) + 1):
                        if lv + ly == 0:
                            continue
                        u, v, x = w[:s], w[s:s + lv], w[s + lv:s + lv + lx]
                        y, z = w[s + lv + lx:s + lv + lx + ly], w[s + lv + lx + ly:]
                        checked += 1
                        if all(pred(u + v * i + x + y * i + z) for i in pumps):
                            survivors.append(f"u={u or EPS} v={v or EPS} x={x or EPS} y={y or EPS} z={z or EPS}")
    else:       # w = x y z, |xy| <= k, y != ε
        for lx in range(0, k):
            for ly in range(1, k - lx + 1):
                x, y, z = w[:lx], w[lx:lx + ly], w[lx + ly:]
                checked += 1
                if all(pred(x + y * i + z) for i in pumps):
                    survivors.append(f"x={x or EPS} y={y} z={z or EPS}")
    lemma = "CFL (uvxyz)" if a.cfl else "regular (xyz)"
    if survivors:
        print(f"{len(survivors)} of {checked} {lemma} decompositions survive pumping with i ∈ {{{a.i}}}, e.g.:")
        for sv in survivors[:8]:
            print("  " + sv)
        print("This w (or this choice of i) does not give a contradiction; pick a different witness.")
        return 1
    print(f"Every one of the {checked} {lemma} decompositions of '{w}' with k = {k} leaves L for some i ∈ {{{a.i}}}.")
    print("This checks one k; the written proof must handle an arbitrary k with the same case analysis.")
    return 0


# -----------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(prog="toc.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="command")

    p = sub.add_parser("render", help="validate + test + write HTML/SVG + print Markdown report")
    p.add_argument("spec")
    p.add_argument("--out", help="output directory (default: the spec's directory)")
    p.add_argument("--trace", nargs="*", help="words to trace in the report (default: one accepted, one rejected test)")
    p.add_argument("--layout", default="auto", help="auto | layered | grid | grid_RxC | circle | linear")
    p.add_argument("--no-svg", action="store_true", help="skip the standalone SVG")
    p.add_argument("--no-validate", action="store_true", help="render a draft even if checks fail")
    p.set_defaults(fn=cmd_render)

    p = sub.add_parser("trace", help="configuration traces for words")
    p.add_argument("spec")
    p.add_argument("words", nargs="+", help="words (use ε for the empty string)")
    p.set_defaults(fn=cmd_trace)

    def gram(p):
        s = p.add_mutually_exclusive_group(required=True)
        s.add_argument("--grammar", help="grammar file (.cfg text or .json)")
        s.add_argument("--text", help='inline grammar, rules separated by ";" e.g. "S -> aSb | ε"')

    for name, fn, hlp in (("check", cmd_check, "validate and classify a grammar"),
                          ("generate", cmd_generate, "list L(G) up to --max-len")):
        p = sub.add_parser(name, help=hlp)
        gram(p)
        p.add_argument("--max-len", type=int, default=5)
        p.set_defaults(fn=fn)

    p = sub.add_parser("derive", help="leftmost derivation(s) and parse-tree page")
    gram(p)
    p.add_argument("--input", required=True)
    p.add_argument("--trees", type=int, default=1)
    p.add_argument("--out", help="HTML page to write")
    p.set_defaults(fn=cmd_derive)

    p = sub.add_parser("ambiguity", help="search for a string with two parse trees")
    gram(p)
    p.add_argument("--max-len", type=int, default=6)
    p.add_argument("--out", help="HTML page with both trees")
    p.set_defaults(fn=cmd_ambiguity)

    p = sub.add_parser("compare", help="compare L(G) with a predicate, machine, or grammar")
    gram(p)
    t = p.add_mutually_exclusive_group(required=True)
    t.add_argument("--predicate", help="python expression in w, e.g. \"w.count('a') == w.count('b')\"")
    t.add_argument("--spec", help="DFA/NFA/PDA spec")
    t.add_argument("--grammar2", help="another grammar file")
    p.add_argument("--alphabet", help="extra symbols to enumerate (e.g. ab)")
    p.add_argument("--max-len", type=int, default=7)
    p.set_defaults(fn=cmd_compare)

    for name, fn, hlp in (("cfg-to-pda", cmd_cfg_to_pda, "CFG → PDA spec (Theorem 1.5.3)"),
                          ("cfg-to-nfa", cmd_cfg_to_nfa, "right-regular grammar → NFA spec (Lemma 1.2.3)")):
        p = sub.add_parser(name, help=hlp)
        gram(p)
        p.add_argument("--out", required=True)
        p.add_argument("--test-len", type=int, default=5)
        p.set_defaults(fn=fn)

    p = sub.add_parser("pump", help="check a pumping-lemma witness against every decomposition for one k")
    p.add_argument("--predicate", required=True, help="the language, as a python expression in w")
    p.add_argument("--word", required=True, help="the witness string (built from k)")
    p.add_argument("--k", type=int, required=True, help="pumping length to test")
    p.add_argument("--cfl", action="store_true", help="use the CFL lemma (uvxyz) instead of the regular one (xyz)")
    p.add_argument("--i", default="0,2", help="pump exponents to try (default 0,2)")
    p.set_defaults(fn=cmd_pump)

    p = sub.add_parser("fa-to-cfg", help="DFA/NFA spec → right-regular grammar (Lemma 1.2.2)")
    p.add_argument("spec")
    p.add_argument("--out")
    p.set_defaults(fn=cmd_fa_to_cfg)

    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
