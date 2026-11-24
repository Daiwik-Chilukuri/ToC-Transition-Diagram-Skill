#!/usr/bin/env python3
"""
test_pipeline.py — verification harness for the automata-pipeline skill.

  Stage 1  spec validation (DFA totality/determinism, PDA rules, test inputs)
  Stage 2  HTML + SVG compilation through the CLI
  Stage 3  test_cases against the Python reference simulators
  Stage 4  the same test_cases against the JavaScript simulator shipped in the
           HTML (run in Node; skipped when Node is not installed)
  Stage 5  grammars: validation, CFG→PDA and regular grammar↔NFA round trips,
           and language checks for the bundled lecture grammars
  Stage 6  CLI behaviour (help, bad input, validation failures, layouts)

Usage: python scripts/test_pipeline.py [--verbose] [--stage N] [--specs-dir DIR]
Exit code 0 only when every check passes. Python standard library only.
"""

import argparse
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"
EXAMPLES = SCRIPTS / "examples"
GRAMMARS = EXAMPLES / "grammars"
sys.path.insert(0, str(SCRIPTS))

from render_automaton import (  # noqa: E402
    PDA_TYPES, build_simulation_data, compile_automaton, auto_layout, simulate, simulate_pda, validate_spec,
)
import cfg_tools  # noqa: E402

# Language definitions for the bundled lecture grammars (checked up to MAX_LEN).
GRAMMAR_LANGUAGES = {
    "anbn": lambda w: re.fullmatch(r"0*1*", w) and w.count("0") == w.count("1"),
    "balanced_parens": lambda w: _balanced(w),
    "expr_unambiguous": lambda w: _expr(w),
    "expr_ambiguous": lambda w: _expr(w),
    "palindromes": lambda w: w == w[::-1],
    "aibj_i_gt_j": lambda w: re.fullmatch(r"a*b*", w) and w.count("a") > w.count("b"),
    "ambmcn_concat": lambda w: (m := re.fullmatch(r"(a*)(b*)c*", w)) and len(m.group(1)) == len(m.group(2)),
    "right_regular_aibj": lambda w: re.fullmatch(r"a*b*", w),
}
UNAMBIGUOUS = {"anbn", "expr_unambiguous", "palindromes", "aibj_i_gt_j", "ambmcn_concat", "right_regular_aibj"}
AMBIGUOUS = {"expr_ambiguous", "balanced_parens"}
MAX_LEN = 6


def _balanced(w):
    depth = 0
    for ch in w:
        depth += 1 if ch == "(" else -1
        if depth < 0:
            return False
    return depth == 0


def _expr(w):
    """Recursive-descent recognizer for E → E+T | T, T → T*F | F, F → (E) | a."""
    pos = 0

    def factor():
        nonlocal pos
        if pos < len(w) and w[pos] == "a":
            pos += 1
            return True
        if pos < len(w) and w[pos] == "(":
            pos += 1
            if expr() and pos < len(w) and w[pos] == ")":
                pos += 1
                return True
        return False

    def chain(item, op):
        nonlocal pos
        if not item():
            return False
        while pos < len(w) and w[pos] == op:
            pos += 1
            if not item():
                return False
        return True

    def term():
        return chain(factor, "*")

    def expr():
        return chain(term, "+")

    return expr() and pos == len(w)


class Stage:
    def __init__(self, name):
        self.name, self.passed, self.failed, self.skipped, self.errors = name, 0, 0, 0, []
        self.t0 = time.time()
        print(f"\n{name}")

    def check(self, ok, label, detail="", verbose=False):
        if ok:
            self.passed += 1
            if verbose:
                print(f"  ✓ {label}")
        else:
            self.failed += 1
            self.errors.append(f"{label}: {detail}")
            print(f"  ✗ {label}: {detail}")

    def skip(self, label):
        self.skipped += 1
        print(f"  - skipped: {label}")

    def done(self):
        self.duration = time.time() - self.t0
        print(f"  {self.passed} passed, {self.failed} failed, {self.skipped} skipped ({self.duration:.2f}s)")
        return self


def rel(p):
    try:
        return str(Path(p).relative_to(REPO_ROOT))
    except ValueError:
        return str(p)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


# -----------------------------------------------------------------------------
def stage_validation(specs, verbose):
    st = Stage("Stage 1: spec validation")
    for p in specs:
        try:
            errs = validate_spec(load(p))
        except json.JSONDecodeError as e:
            errs = [f"JSON error: {e}"]
        st.check(not errs, rel(p), "; ".join(errs[:4]), verbose)

    bad_dfa = {"type": "dfa", "alphabet": ["0", "1"],
               "states": [{"id": "a", "is_start": True}, {"id": "b"}],
               "transitions": [{"from": "a", "to": "b", "symbols": ["0"]}, {"from": "a", "to": "a", "symbols": ["0"]}]}
    errs = validate_spec(bad_dfa)
    st.check(any("not total" in e for e in errs) and any("not deterministic" in e for e in errs),
             "partial, nondeterministic DFA is rejected", str(errs), verbose)
    st.check(any("not an alphabet symbol" in e for e in validate_spec({**bad_dfa, "alphabet": ["0", "ε"]})),
             "ε in alphabet is rejected", "", verbose)
    return st.done()


def stage_compile(specs, verbose):
    st = Stage("Stage 2: HTML + SVG compilation (CLI)")
    with tempfile.TemporaryDirectory() as tmp:
        for p in specs:
            html_p, svg_p = Path(tmp) / f"{p.stem}.html", Path(tmp) / f"{p.stem}.svg"
            proc = subprocess.run([sys.executable, str(SCRIPTS / "render_automaton.py"), "--spec", str(p),
                                   "--out", str(html_p), "--svg", str(svg_p)], capture_output=True, text=True)
            problems = [] if proc.returncode == 0 else [proc.stderr.strip()[:300]]
            if not problems:
                page, svg = html_p.read_text(encoding="utf-8"), svg_p.read_text(encoding="utf-8")
                for marker in ("<!DOCTYPE html>", "<svg", "/*CORE-BEGIN*/", "function startFrame", "function accepts", 'id="tapeDisplay"'):
                    if marker not in page:
                        problems.append(f"HTML missing {marker}")
                for marker in ("<svg", "</svg>", "<circle", "<text", "start-arrow"):
                    if marker not in svg:
                        problems.append(f"SVG missing {marker}")
            st.check(not problems, rel(p), "; ".join(problems), verbose)
    return st.done()


def stage_python_sim(specs, verbose):
    st = Stage("Stage 3: test_cases vs Python reference simulators")
    total = 0
    for p in specs:
        spec = load(p)
        data = build_simulation_data(spec)
        wrong, truncated = [], 0
        for tc in spec.get("test_cases", []):
            total += 1
            if data["type"] in PDA_TYPES:
                res = simulate_pda(data, tc["input"])
                got, truncated = res["accepted"], truncated + (res["truncated"] and not res["accepted"])
            else:
                got = simulate(data, tc["input"])
            if got != tc["expected"]:
                wrong.append(tc["input"] or "ε")
        if not spec.get("test_cases"):
            st.skip(f"{rel(p)} has no test_cases")
            continue
        detail = f"wrong on {wrong[:5]}" + (f"; {truncated} rejections hit the search bound" if truncated else "")
        st.check(not wrong, f"{rel(p)} ({len(spec['test_cases'])} cases)", detail, verbose)
    print(f"  {total} membership checks")
    return st.done()


NODE_HARNESS = r"""
const fs = require("fs");
const jobs = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const results = [];
for (const job of jobs) {
  const run = new Function("AUTOMATON_SPEC", "inputs", job.core + "\nreturn inputs.map(w => accepts(w).accepted);");
  results.push(run(job.data, job.inputs));
}
process.stdout.write(JSON.stringify(results));
"""


def stage_js_sim(specs, verbose):
    st = Stage("Stage 4: test_cases vs the shipped JavaScript simulator (Node)")
    node = shutil.which("node")
    if not node:
        st.skip("node not installed; the HTML simulator logic was not executed")
        return st.done()
    jobs, names, expected = [], [], []
    with tempfile.TemporaryDirectory() as tmp:
        for p in specs:
            spec = load(p)
            if not spec.get("test_cases"):
                continue
            out = Path(tmp) / f"{p.stem}.html"
            import contextlib
            with contextlib.redirect_stdout(io.StringIO()):
                compile_automaton(auto_layout(spec, "auto"), str(out))
            page = out.read_text(encoding="utf-8")
            core = page.split("/*CORE-BEGIN*/", 1)[1].split("/*CORE-END*/", 1)[0]
            jobs.append({"core": core, "data": build_simulation_data(spec), "inputs": [t["input"] for t in spec["test_cases"]]})
            names.append(p)
            expected.append([t["expected"] for t in spec["test_cases"]])
        job_file = Path(tmp) / "jobs.json"
        job_file.write_text(json.dumps(jobs), encoding="utf-8")
        harness = Path(tmp) / "harness.js"
        harness.write_text(NODE_HARNESS, encoding="utf-8")
        proc = subprocess.run([node, str(harness), str(job_file)], capture_output=True, text=True)
    if proc.returncode != 0:
        st.check(False, "node harness", proc.stderr.strip()[:500])
        return st.done()
    for p, got, exp in zip(names, json.loads(proc.stdout), expected):
        wrong = [jobs[names.index(p)]["inputs"][i] or "ε" for i, (g, e) in enumerate(zip(got, exp)) if g != e]
        st.check(not wrong, f"{rel(p)} (JS)", f"wrong on {wrong[:5]}", verbose)
    return st.done()


def stage_grammars(verbose):
    st = Stage("Stage 5: grammars and conversions")
    for path in sorted(GRAMMARS.glob("*.cfg")) + sorted(GRAMMARS.glob("*.json")):
        name = path.stem
        try:
            g = cfg_tools.load_grammar(str(path))
        except cfg_tools.GrammarError as e:
            st.check(False, rel(path), str(e))
            continue
        lang = cfg_tools.generate(g, MAX_LEN)
        words = list(cfg_tools.all_words(g.terminals, MAX_LEN))

        if name in GRAMMAR_LANGUAGES:
            pred = GRAMMAR_LANGUAGES[name]
            wrong = [w or "ε" for w in words if (w in lang) != bool(pred(w))]
            st.check(not wrong, f"{name}: L(G) matches its lecture language up to length {MAX_LEN}", f"differs on {wrong[:5]}", verbose)
        parser_wrong = [w or "ε" for w in words[:300] if cfg_tools.Parser(g, w).accepts() != (w in lang)]
        st.check(not parser_wrong, f"{name}: parser agrees with generator", f"differs on {parser_wrong[:5]}", verbose)

        if name in UNAMBIGUOUS or name in AMBIGUOUS:
            amb = next((w for w in sorted(lang, key=len) if cfg_tools.Parser(g, w).count() >= 2), None)
            st.check((amb is None) == (name in UNAMBIGUOUS), f"{name}: ambiguity search",
                     f"found ambiguous '{amb}'" if amb is not None else "no ambiguous string found", verbose)

        pda = cfg_tools.to_pda(g, test_len=4)
        errs = validate_spec(pda)
        data = build_simulation_data(pda)
        wrong = [t["input"] or "ε" for t in pda["test_cases"] if simulate_pda(data, t["input"])["accepted"] != t["expected"]]
        st.check(not errs and not wrong, f"{name}: Theorem 1.5.3 PDA accepts exactly L(G) up to length 4",
                 "; ".join(errs[:3]) or f"differs on {wrong[:5]}", verbose)

        if g.classify().startswith("right regular"):
            nfa = cfg_tools.to_nfa(g, test_len=MAX_LEN)
            wrong = [t["input"] or "ε" for t in nfa["test_cases"] if simulate(nfa, t["input"]) != t["expected"]]
            st.check(not validate_spec(nfa) and not wrong, f"{name}: Lemma 1.2.3 NFA accepts exactly L(G)", f"differs on {wrong[:5]}", verbose)

    for path in sorted(EXAMPLES.glob("*.json")):
        spec = load(path)
        if spec.get("type") in PDA_TYPES:
            continue
        g = cfg_tools.from_nfa(spec)
        lang = cfg_tools.generate(g, MAX_LEN)
        wrong = [w or "ε" for w in cfg_tools.all_words(spec["alphabet"], MAX_LEN) if (w in lang) != simulate(spec, w)]
        st.check(not wrong, f"{path.stem}: Lemma 1.2.2 grammar generates L(M)", f"differs on {wrong[:5]}", verbose)

    g = cfg_tools.load_grammar(text="E -> E+E | E*E | (E) | a")
    p = cfg_tools.Parser(g, "a+a*a")
    trees = p.trees(limit=2)
    st.check(p.count() == 2 and len(trees) == 2 and trees[0] != trees[1]
             and all(cfg_tools.tree_yield(t) == "a+a*a" for t in trees), "G4: a+a*a has exactly two parse trees (p. 12)", "", verbose)
    g = cfg_tools.load_grammar(str(GRAMMARS / "balanced_parens.cfg"))
    trees = cfg_tools.Parser(g, "(())()").trees(limit=2)
    st.check(len(trees) == 2 and all(cfg_tools.tree_yield(t) == "(())()" for t in trees),
             "G2: (())() has two distinct parse trees (p. 10)", "", verbose)
    return st.done()


def stage_cli(verbose):
    st = Stage("Stage 6: CLI behaviour")
    render = [sys.executable, str(SCRIPTS / "render_automaton.py")]
    cfg = [sys.executable, str(SCRIPTS / "cfg_tools.py")]
    sample = EXAMPLES / "fig1_10_product_union.json"
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)

        def run(cmd):
            return subprocess.run(cmd, capture_output=True, text=True)

        r = run(render + ["--help"])
        st.check(r.returncode == 0 and "--spec" in r.stdout, "render --help", r.stderr, verbose)
        st.check(run(render).returncode != 0, "render without arguments fails", "", verbose)
        st.check(run(render + ["--spec", str(t / "missing.json"), "--out", str(t / "x.html")]).returncode == 1,
                 "missing spec exits 1", "", verbose)
        bad = t / "bad.json"
        bad.write_text(json.dumps({"type": "dfa", "alphabet": ["0"], "states": [{"id": "a", "is_start": True}],
                                   "transitions": []}), encoding="utf-8")
        r = run(render + ["--spec", str(bad), "--out", str(t / "bad.html")])
        st.check(r.returncode == 2 and "not total" in r.stderr, "partial DFA exits 2 with a reason", r.stderr, verbose)
        wrong_tc = t / "wrong_tc.json"
        spec = load(EXAMPLES / "decimal_mod3.json")
        spec["test_cases"] = [{"input": "1", "expected": True}]
        wrong_tc.write_text(json.dumps(spec), encoding="utf-8")
        r = run(render + ["--spec", str(wrong_tc), "--out", str(t / "w.html")])
        st.check(r.returncode == 2 and "disagree" in r.stderr, "wrong test_case blocks rendering", r.stderr, verbose)
        for layout in ("auto", "linear", "circle", "grid_2x3"):
            r = run(render + ["--spec", str(sample), "--out", str(t / f"{layout}.html"), "--svg", str(t / f"{layout}.svg"), "--layout", layout])
            st.check(r.returncode == 0 and (t / f"{layout}.svg").exists(), f"layout {layout}", r.stderr, verbose)

        anbn = str(GRAMMARS / "anbn.cfg")
        r = run(cfg + ["derive", "--grammar", anbn, "--input", "0011", "--out", str(t / "tree.html"), "--svg", str(t / "tree.svg")])
        st.check(r.returncode == 0 and "S ⇒ 0S1 ⇒ 00S11 ⇒ 0011" in r.stdout and (t / "tree.html").exists(),
                 "cfg_tools derive writes leftmost derivation and parse tree", r.stdout + r.stderr, verbose)
        r = run(cfg + ["compare", "--text", "S -> aSb | ε", "--predicate", "w.count('a') == w.count('b')", "--max-len", "4"])
        st.check(r.returncode == 1 and "'ba'" in r.stdout, "cfg_tools compare reports the shortest counterexample", r.stdout, verbose)
        r = run(cfg + ["to-pda", "--grammar", anbn, "--out", str(t / "pda.json")])
        r2 = run(render + ["--spec", str(t / "pda.json"), "--out", str(t / "pda.html")])
        st.check(r.returncode == 0 and r2.returncode == 0, "cfg_tools to-pda output renders", r.stderr + r2.stderr, verbose)
        r = run(cfg + ["check", "--text", "S -> aS | A"])
        st.check(r.returncode == 2 and "has no rules" in r.stderr, "undefined variable is reported", r.stdout + r.stderr, verbose)
    return st.done()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--verbose", "-v", action="store_true")
    ap.add_argument("--stage", type=int, choices=range(1, 7))
    ap.add_argument("--specs-dir", default=str(REPO_ROOT / "specs"), help="extra working specs to include (if present)")
    args = ap.parse_args()

    specs = sorted(EXAMPLES.glob("*.json"))
    extra = Path(args.specs_dir)
    if extra.is_dir():
        specs += sorted(extra.glob("*.json"))
    print(f"Checking {len(specs)} machine specs and {len(list(GRAMMARS.glob('*.*')))} grammars")

    stages = {
        1: lambda: stage_validation(specs, args.verbose),
        2: lambda: stage_compile(specs, args.verbose),
        3: lambda: stage_python_sim(specs, args.verbose),
        4: lambda: stage_js_sim(specs, args.verbose),
        5: lambda: stage_grammars(args.verbose),
        6: lambda: stage_cli(args.verbose),
    }
    results = [fn() for n, fn in stages.items() if args.stage in (None, n)]

    print("\n" + "=" * 78)
    for r in results:
        print(f"  {r.name:<62} {r.passed:>4} ✓ {r.failed:>3} ✗ {r.skipped:>2} -")
    failed = sum(r.failed for r in results)
    print("=" * 78)
    print("  ALL CHECKS PASSED" if not failed else f"  {failed} CHECK(S) FAILED")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
