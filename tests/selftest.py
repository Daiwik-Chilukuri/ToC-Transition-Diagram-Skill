#!/usr/bin/env python3
"""
selftest.py — maintainer checks for the theory-of-computation skill (not used by agents at answer time).

  1 specs        every fixture and bundled example loads and validates; bad specs are rejected
  2 python sim   every test string against the Python reference simulators
  3 js sim       the same strings against the simulator shipped in the HTML (Node; skipped if absent)
  4 pages        toc.py render writes HTML+SVG for every spec; offline fallbacks contain no raw TeX
  5 grammars     lecture grammars vs independent recognizers; CFG→PDA, grammar↔NFA round trips; ambiguity
  6 cli          exit codes and messages of toc.py

Run: python tests/selftest.py [-v] [--stage N]
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / ".agents" / "skills" / "theory-of-computation"
SCRIPTS = SKILL / "scripts"
TOC = SCRIPTS / "toc.py"
FIX = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(SCRIPTS))

from toclib import grammar as G  # noqa: E402
from toclib.machine import from_dict, load, validate  # noqa: E402
from toclib.simulate import accepts, failing_tests, js_data, pda_search  # noqa: E402
from toclib import tm as TM  # noqa: E402

MAX_LEN = 6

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
    def __init__(self, name, verbose):
        self.name, self.verbose, self.passed, self.failed, self.skipped = name, verbose, 0, 0, 0
        self.t0 = time.time()
        print(f"\n{name}")

    def check(self, ok, label, detail=""):
        if ok:
            self.passed += 1
            if self.verbose:
                print(f"  ✓ {label}")
        else:
            self.failed += 1
            print(f"  ✗ {label}: {detail}")

    def skip(self, label):
        self.skipped += 1
        print(f"  - skipped: {label}")

    def done(self):
        print(f"  {self.passed} passed, {self.failed} failed, {self.skipped} skipped ({time.time() - self.t0:.2f}s)")
        return self


def rel(p):
    return str(Path(p).relative_to(ROOT))


def machine_specs():
    return (sorted(FIX.glob("finite/*.json")) + sorted(FIX.glob("pushdown/*.json")) + sorted(FIX.glob("turing/*.json"))
            + sorted((SKILL / "examples").glob("*.json")))


def run(*args):
    return subprocess.run([sys.executable, str(TOC), *map(str, args)], capture_output=True, text=True, encoding="utf-8")


# -----------------------------------------------------------------------------
def stage_specs(v):
    st = Stage("1 specs: load + validate", v)
    for p in machine_specs():
        errs = validate(load(p))
        st.check(not errs, rel(p), "; ".join(errs[:3]))
    bad = from_dict({"type": "dfa", "alphabet": "01", "start": "a", "delta": {"a": {"0": ["a", "b"]}}})
    errs = validate(bad)
    st.check(any("not total" in e for e in errs) and any("not deterministic" in e for e in errs),
             "partial / nondeterministic DFA rejected", str(errs))
    st.check(any("not an alphabet symbol" in e for e in validate(from_dict({"type": "nfa", "alphabet": ["0", "ε"], "start": "a", "delta": {}}))),
             "ε in the alphabet rejected")
    pda = from_dict({"type": "pda", "alphabet": "a", "stack_alphabet": "$", "start": "p", "delta": {"p": [["a", "X", "ε", "p"]]}})
    st.check(any("not in stack_alphabet" in e for e in validate(pda)), "undeclared stack symbol rejected")
    compact = from_dict({"type": "pda", "alphabet": "01", "stack_alphabet": "0$", "start": "q", "accept": ["q"],
                         "delta": {"q": ["0, ε -> 0 q", "ε, $ -> ε q"]}})
    st.check(not validate(compact) and len(compact.rules) == 2 and compact.rules[0]["push"] == ["0"], "string-form PDA rules parse")
    return st.done()


def stage_python(v):
    st = Stage("2 python sim: test strings", v)
    total = 0
    for p in machine_specs():
        m = load(p)
        n = len(m.tests) + len(m.loop_tests) + len(m.output_tests) + len(getattr(m, "config_tests", {}))
        total += n
        wrong = [w or "ε" for w, *_ in failing_tests(m)]
        cut = sum(1 for w, e in m.tests if m.kind == "pda" and not e and pda_search(m, w)["truncated"])
        if not n:
            st.skip(f"{rel(p)} has no tests")
            continue
        st.check(not wrong, f"{rel(p)} ({n})", f"wrong on {wrong[:5]}" + (f"; {cut} bounded rejections" if cut else ""))
    print(f"  {total} membership checks")
    return st.done()


NODE = r"""
const fs = require("fs");
const sim = fs.readFileSync(process.argv[2], "utf8");
const jobs = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const out = jobs.map(job => new Function("SPEC", "words", sim +
  "\nreturn words.map(w => SPEC.kind === 'tm' ? tmFinal(w) : accepts(w).accepted);")(job.spec, job.words));
process.stdout.write(JSON.stringify(out));
"""


def stage_js(v):
    st = Stage("3 js sim: shipped simulator in Node", v)
    node = shutil.which("node")
    if not node:
        st.skip("node not installed")
        return st.done()
    def words_of(m):
        return list(dict.fromkeys([w for w, _ in m.tests] + m.loop_tests + list(m.output_tests) + list(getattr(m, "config_tests", {}))))
    specs = [p for p in machine_specs() if words_of(load(p))]
    machines = [load(p) for p in specs]
    jobs = [{"spec": js_data(m), "words": words_of(m)} for m in machines]
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
        (Path(tmp) / "h.js").write_text(NODE, encoding="utf-8")
        proc = subprocess.run([node, str(Path(tmp) / "h.js"), str(SCRIPTS / "toclib/assets/sim.js"), str(Path(tmp) / "jobs.json")],
                              capture_output=True, text=True)
    if proc.returncode:
        st.check(False, "node harness", proc.stderr[:400])
        return st.done()
    for p, m, got in zip(specs, machines, json.loads(proc.stdout)):
        if m.kind == "tm":
            wrong = []
            for w, g in zip(words_of(m), got):
                r = TM.run(m, w, keep=False)
                q, tape, head = r["configs"][-1]
                if (g["status"], g["state"], g["tape"].rstrip(m.blank), g["head"]) != (r["status"], q, "".join(tape).rstrip(m.blank), head):
                    wrong.append(w or "ε")
            st.check(not wrong, f"{rel(p)} (JS, final configurations)", f"differs on {wrong[:5]}")
            continue
        wrong = [w or "ε" for (w, e), g in zip(m.tests, got) if g != e]
        st.check(not wrong, f"{rel(p)} (JS)", f"wrong on {wrong[:5]}")
    return st.done()


def stage_pages(v):
    st = Stage("4 pages: render HTML + SVG", v)
    with tempfile.TemporaryDirectory() as tmp:
        for p in machine_specs():
            r = run("render", p, "--out", tmp)
            name = load(p).name
            html_p, svg_p = Path(tmp) / f"{name}.html", Path(tmp) / f"{name}.svg"
            problems = [] if r.returncode == 0 else [r.stderr.strip()[:300]]
            if not problems:
                page = html_p.read_text(encoding="utf-8")
                for marker in ("<svg", 'id="word"', "function startFrame", "katex", "Formal definition"):
                    if marker not in page:
                        problems.append(f"missing {marker}")
                fallbacks = re.findall(r'data-tex="[^"]*">([^<]*)<', page)
                raw = [f for f in fallbacks if "\\" in f]
                if raw:
                    problems.append(f"raw TeX in offline fallback: {raw[:2]}")
                if "<circle" not in svg_p.read_text(encoding="utf-8"):
                    problems.append("svg has no states")
                if "$" not in r.stdout or "Traces" not in r.stdout:
                    problems.append("report missing tuple/traces")
            st.check(not problems, rel(p), "; ".join(problems))
        # hide_reject: q_rej and its edges leave the diagram, the caption says so, δ keeps them
        src = json.loads((SKILL / "examples" / "tm_decider_anbn.json").read_text(encoding="utf-8"))
        src.update(name="hide_reject_check", hide_reject=True)
        spec_p = Path(tmp) / "hide_reject_check.json"
        spec_p.write_text(json.dumps(src), encoding="utf-8")
        r = run("render", str(spec_p), "--out", tmp)
        problems = [] if r.returncode == 0 else [r.stderr.strip()[:300]]
        if not problems:
            svg = (Path(tmp) / "hide_reject_check.svg").read_text(encoding="utf-8")
            page = (Path(tmp) / "hide_reject_check.html").read_text(encoding="utf-8")
            if 'data-state="qrej"' in svg or 'data-state="qacc"' not in svg:
                problems.append("q_rej still drawn (or q_acc missing)")
            if "are not drawn" not in page:
                problems.append("caption does not state the q_rej convention")
            if "(q_{\\text{rej}}" not in r.stdout:
                problems.append("δ-table lost the q_rej moves")
        st.check(not problems, "hide_reject option", "; ".join(problems))
    return st.done()


def stage_grammars(v):
    st = Stage("5 grammars and conversions", v)
    for path in sorted((FIX / "grammars").glob("*.cfg")) + [SKILL / "examples" / "grammar_anbn.cfg"]:
        g = G.load_grammar(str(path))
        name = path.stem
        lang = G.generate(g, MAX_LEN)
        words = list(G.all_words(g.terminals, MAX_LEN))
        if name in GRAMMAR_LANGUAGES:
            wrong = [w or "ε" for w in words if (w in lang) != bool(GRAMMAR_LANGUAGES[name](w))]
            st.check(not wrong, f"{name}: matches its lecture language (≤{MAX_LEN})", f"differs on {wrong[:5]}")
        wrong = [w or "ε" for w in words[:300] if G.Parser(g, w).accepts() != (w in lang)]
        st.check(not wrong, f"{name}: parser agrees with generator", f"differs on {wrong[:5]}")
        if name in UNAMBIGUOUS | AMBIGUOUS:
            amb = next((w for w in sorted(lang, key=len) if G.Parser(g, w).count() >= 2), None)
            st.check((amb is None) == (name in UNAMBIGUOUS), f"{name}: ambiguity", f"found '{amb}'" if amb is not None else "none found")
        pda = from_dict(G.to_pda(g, test_len=4))
        wrong = [w or "ε" for w, e in pda.tests if accepts(pda, w) != e]
        st.check(not validate(pda) and not wrong, f"{name}: CFG→PDA accepts exactly L(G) (≤4)", f"differs on {wrong[:5]}")
        if g.classify().startswith("right regular"):
            nfa = from_dict(G.to_nfa(g, test_len=MAX_LEN))
            wrong = [w or "ε" for w, e in nfa.tests if accepts(nfa, w) != e]
            st.check(not validate(nfa) and not wrong, f"{name}: grammar→NFA accepts exactly L(G)", f"differs on {wrong[:5]}")
    for p in sorted(FIX.glob("finite/*.json")):
        m = load(p)
        lang = G.generate(G.from_fa(m), MAX_LEN)
        wrong = [w or "ε" for w in G.all_words(m.alphabet, MAX_LEN) if (w in lang) != accepts(m, w)]
        st.check(not wrong, f"{p.stem}: FA→grammar generates L(M)", f"differs on {wrong[:5]}")
    g = G.load_grammar(text="E -> E+E | E*E | (E) | a")
    p = G.Parser(g, "a+a*a")
    trees = p.trees(limit=2)
    st.check(p.count() == 2 and len(trees) == 2 and all(G.tree_yield(t) == "a+a*a" for t in trees), "G4: a+a*a has two trees")
    g = G.load_grammar(str(FIX / "grammars" / "balanced_parens.cfg"))
    trees = G.Parser(g, "(())()").trees(limit=2)
    st.check(len(trees) == 2 and trees[0] != trees[1], "G2: (())() has two trees")
    return st.done()


def stage_cli(v):
    st = Stage("6 cli", v)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        r = run("--help")
        st.check(r.returncode == 0 and "render" in r.stdout and "cfg-to-pda" in r.stdout, "--help lists commands")
        st.check(run("render", t / "missing.json").returncode == 2, "missing spec exits 2")
        bad = t / "bad.json"
        bad.write_text(json.dumps({"type": "dfa", "alphabet": "0", "start": "a", "delta": {}}), encoding="utf-8")
        r = run("render", bad)
        st.check(r.returncode == 2 and "not total" in r.stderr and not (t / "bad.html").exists(), "invalid DFA: exit 2, nothing written", r.stderr)
        wrong = t / "wrong.json"
        wrong.write_text(json.dumps({"type": "dfa", "alphabet": "0", "start": "a", "accept": ["a"], "delta": {"a": {"0": "a"}},
                                     "tests": {"reject": ["0"]}}), encoding="utf-8")
        r = run("render", wrong)
        st.check(r.returncode == 2 and "disagree" in r.stderr, "disagreeing test blocks rendering", r.stderr)
        ex = SKILL / "examples" / "dfa_even_zeros.json"
        r = run("render", ex, "--out", t, "--trace", "0110", "ε")
        st.check(r.returncode == 0 and r"\vdash" in r.stdout and (t / "even_zeros.html").exists(), "render prints report and writes page", r.stderr)
        r = run("trace", SKILL / "examples" / "pda_0n1n.json", "0011")
        st.check(r.returncode == 0 and "(q4, ε, ε)" in r.stdout, "trace prints PDA witness", r.stdout + r.stderr)
        r = run("derive", "--text", "S -> 0S1 | ε", "--input", "0011", "--out", t / "tree.html")
        st.check(r.returncode == 0 and "S ⇒ 0S1 ⇒ 00S11 ⇒ 0011" in r.stdout and (t / "tree.html").exists(), "derive", r.stdout + r.stderr)
        r = run("compare", "--text", "S -> aSb | ε", "--predicate", "w.count('a') == w.count('b')", "--max-len", "4")
        st.check(r.returncode == 1 and "'ba'" in r.stdout, "compare reports shortest counterexample", r.stdout)
        r = run("cfg-to-pda", "--grammar", SKILL / "examples" / "grammar_anbn.cfg", "--out", t / "pda.json")
        st.check(r.returncode == 0 and run("render", t / "pda.json").returncode == 0, "cfg-to-pda output renders", r.stderr)
        r = run("pump", "--cfl", "--predicate", "(m:=__import__('re').fullmatch('(a*)(b*)(c*)',w)) and len(m[1])==len(m[2])==len(m[3])",
                "--word", "aaabbbccc", "--k", "3")
        st.check(r.returncode == 0 and "Every one" in r.stdout, "pump confirms a^k b^k c^k as a CFL witness", r.stdout + r.stderr)
        r = run("pump", "--cfl", "--predicate", "w.count('a') == w.count('b')", "--word", "abab", "--k", "4")
        st.check(r.returncode == 1 and "survive" in r.stdout, "pump rejects a bad witness", r.stdout + r.stderr)
        r = run("trace", FIX / "turing" / "tm_anbn.json", "aabb")
        st.check(r.returncode == 0 and "(q4, #$a[$]b)" in r.stdout and "accepted" in r.stdout, "TM trace matches the lecture (p. 17)", r.stdout + r.stderr)
        r = run("render", SKILL / "examples" / "tm_compute_successor.json", "--out", t)
        st.check(r.returncode == 0 and "with output '1100'" in r.stdout, "TM compute render reports output", r.stdout + r.stderr)
        r = run("check", "--text", "S -> aS | A")
        st.check(r.returncode == 2 and "has no rules" in r.stderr, "undefined variable reported", r.stderr)
    return st.done()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--stage", type=int, choices=range(1, 7))
    a = ap.parse_args()
    stages = [stage_specs, stage_python, stage_js, stage_pages, stage_grammars, stage_cli]
    results = [fn(a.verbose) for i, fn in enumerate(stages, 1) if a.stage in (None, i)]
    failed = sum(r.failed for r in results)
    print("\n" + ("ALL CHECKS PASSED" if not failed else f"{failed} CHECK(S) FAILED"))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
