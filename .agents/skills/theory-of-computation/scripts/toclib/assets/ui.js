// Page behaviour: math rendering, theme, and the step-by-step simulator.

function renderMath(el, tex, plain, display) {
  if (window.katex) {
    try { katex.render(tex, el, { throwOnError: false, displayMode: !!display }); return; } catch (e) { /* fall through */ }
  }
  el.textContent = plain !== undefined ? plain : tex;
}

function renderStaticMath() {
  document.querySelectorAll("[data-tex]").forEach(el => {
    renderMath(el, el.dataset.tex, el.textContent, el.classList.contains("display"));
  });
}

function setupTheme() {
  const root = document.documentElement, btn = document.getElementById("theme");
  let saved = null;
  try { saved = localStorage.getItem("toc-theme"); } catch (e) { /* storage unavailable */ }
  if (saved) root.dataset.theme = saved;
  btn.addEventListener("click", () => {
    const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    root.dataset.theme = dark ? "light" : "dark";
    try { localStorage.setItem("toc-theme", root.dataset.theme); } catch (e) { /* ignore */ }
  });
}

// ---------------------------------------------------------------------------
const TT = { "$": "\\$", "#": "\\#", "%": "\\%", "{": "\\{", "}": "\\}", "_": "\\_", "&": "\\&", "⊥": "\\bot" };
function wordTex(w) { return w ? "\\mathtt{" + Array.from(w).map(c => TT[c] || c).join("") + "}" : "\\varepsilon"; }
function stackStr(tokens) { return tokens.join(tokens.every(t => t.length === 1) ? "" : " "); }

function setTex(states) {
  const ids = SPEC.states.filter(q => states.has(q));
  if (!ids.length) return "\\emptyset";
  if (SPEC.kind === "dfa" && ids.length === 1) return SPEC.tex[ids[0]];
  return "\\{" + ids.map(q => SPEC.tex[q]).join(", ") + "\\}";
}
function setPlain(states) {
  const ids = SPEC.states.filter(q => states.has(q)).map(q => SPEC.label[q]);
  if (!ids.length) return "∅";
  return SPEC.kind === "dfa" && ids.length === 1 ? ids[0] : "{" + ids.join(", ") + "}";
}
function configTex(n, input) {
  return "(" + SPEC.tex[n.state] + ",\\ " + wordTex(input.slice(n.pos)) + ",\\ " + wordTex(stackStr(n.stack)) + ")";
}
function configPlain(n, input) {
  return "(" + SPEC.label[n.state] + ", " + (input.slice(n.pos) || "ε") + ", " + (stackStr(n.stack) || "ε") + ")";
}

// ---------------------------------------------------------------------------
const $ = id => document.getElementById(id);
let input = "", frames = [], timer = null;

function current() { return frames[frames.length - 1]; }
function finished(f) { return SPEC.kind === "tm" ? f.status !== null : (f.pos >= input.length || frameDead(f)); }
function stop() { if (timer) { clearInterval(timer); timer = null; $("play").textContent = "Run"; } }

function mathItem(tex, plain, cls) {
  const li = document.createElement("li");
  if (cls) li.className = cls;
  const span = document.createElement("span");
  renderMath(span, tex, plain);
  li.appendChild(span);
  return li;
}

function tmConfigTex(c) {
  let last = 0;
  c.tape.forEach((x, i) => { if (x !== SPEC.blank) last = i; });
  const end = Math.max(last, c.head), cells = [];
  for (let i = 0; i <= end; i++) { const t = wordTex(c.tape[i] === undefined ? SPEC.blank : c.tape[i]); cells.push(i === c.head ? "\\underline{" + t + "}" : t); }
  return "(" + SPEC.tex[c.state] + ",\\ " + cells.join("") + ")";
}
function tmConfigPlain(c) {
  let last = 0;
  c.tape.forEach((x, i) => { if (x !== SPEC.blank) last = i; });
  let s = "";
  for (let i = 0; i <= Math.max(last, c.head); i++) { const x = c.tape[i] === undefined ? SPEC.blank : c.tape[i]; s += i === c.head ? "[" + x + "]" : x; }
  return "(" + SPEC.label[c.state] + ", " + s + ")";
}
function drawTM(f) {
  const tape = $("tape");
  tape.innerHTML = "";
  const n = Math.max(f.tape.length, f.head + 1) + 2;
  for (let i = 0; i < n; i++) {
    const c = document.createElement("span");
    c.className = "cell" + (i === f.head ? " head" : "") + ((f.tape[i] === undefined || f.tape[i] === SPEC.blank) ? " read" : "");
    c.textContent = f.tape[i] === undefined ? SPEC.blank : f.tape[i];
    tape.appendChild(c);
  }
  const list = $("trace");
  list.innerHTML = "";
  const from = Math.max(0, frames.length - 14);
  if (from > 0) list.appendChild(mathItem("\\cdots", "…", "meta"));
  frames.slice(from).forEach((fr, i) => list.appendChild(mathItem(tmConfigTex(fr), tmConfigPlain(fr), from + i === frames.length - 1 ? "now" : "")));
  const verdict = $("verdict");
  verdict.className = "verdict";
  if (!f.status) { verdict.textContent = "Step " + f.steps + ": in state " + SPEC.label[f.state] + "."; return; }
  const msg = {
    accept: ["ok", "Accepted.", "Halted in " + SPEC.label[f.state] + " after " + f.steps + " steps."],
    reject: ["bad", "Rejected.", "Halted in " + SPEC.label[f.state] + " after " + f.steps + " steps."],
    halt: ["ok", "Halted.", ""],
    stuck: ["bad", "Rejected (no move).", "δ is undefined here; the lecture's δ is total, so this is an implicit reject."],
    loop: ["bad", "Loops forever.", "A configuration repeated, so the machine never halts on this input."],
    limit: ["bad", "No halt yet.", "Stopped after " + f.steps + " steps; the machine may loop."],
  }[f.status];
  verdict.classList.add(msg[0]);
  verdict.innerHTML = "<strong>" + msg[1] + "</strong> " + msg[2];
  if (f.status === "halt") {
    const out = tmOutput(f);
    verdict.innerHTML += out === null ? "Tape is not of the form #y#̲, so the output is undefined." : "Output: <code>" + (out || "ε") + "</code> after " + f.steps + " steps.";
  }
}

function draw() {
  const f = current();
  document.querySelectorAll(".node").forEach(el => el.classList.remove("active"));
  for (const q of frameStates(f)) { const el = document.querySelector('.node[data-state="' + CSS.escape(q) + '"]'); if (el) el.classList.add("active"); }

  if (SPEC.kind === "tm") return drawTM(f);
  const tape = $("tape");
  tape.innerHTML = "";
  const cells = input.length ? Array.from(input) : ["ε"];
  cells.forEach((ch, i) => {
    const c = document.createElement("span");
    c.className = "cell" + (i < f.pos ? " read" : "") + (i === f.pos && input.length ? " head" : "") + (!input.length ? " empty" : "");
    c.textContent = ch;
    tape.appendChild(c);
  });
  if (input.length && f.pos >= input.length) { const end = document.createElement("span"); end.className = "cell end head"; end.textContent = "⊣"; tape.appendChild(end); }

  const list = $("trace");
  list.innerHTML = "";
  if (SPEC.kind !== "pda") {
    frames.forEach((fr, i) => list.appendChild(mathItem(
      "(" + setTex(fr.active) + ",\\ " + wordTex(input.slice(fr.pos)) + ")",
      "(" + setPlain(fr.active) + ", " + (input.slice(fr.pos) || "ε") + ")",
      i === frames.length - 1 ? "now" : "")));
  } else {
    const shown = f.ids.slice(0, 10).map(i => f.run.nodes[i]);
    const head = document.createElement("div");
    head.className = "configs-head";
    head.textContent = f.ids.length + " reachable configuration" + (f.ids.length === 1 ? "" : "s") + " after reading " +
      (f.pos ? "“" + input.slice(0, f.pos) + "”" : "nothing") + " (state, unread input, stack top first):";
    const ul = document.createElement("ul");
    ul.className = "configs";
    shown.forEach(n => ul.appendChild(mathItem(configTex(n, input), configPlain(n, input))));
    if (f.ids.length > shown.length) ul.appendChild(mathItem("\\dots", "…"));
    list.appendChild(head);
    list.appendChild(ul);
  }

  const verdict = $("verdict");
  verdict.className = "verdict";
  if (!finished(f)) {
    verdict.textContent = "Reading symbol " + (f.pos + 1) + " of " + input.length + ".";
    return;
  }
  const ok = frameAccepts(f, input);
  verdict.classList.add(ok ? "ok" : "bad");
  if (SPEC.kind === "pda") {
    if (ok) {
      verdict.innerHTML = "<strong>Accepted.</strong> One accepting computation:";
      const w = witness(f, input), ol = document.createElement("ol");
      ol.className = "witness";
      w.forEach(n => ol.appendChild(mathItem(configTex(n, input), configPlain(n, input))));
      verdict.appendChild(ol);
    } else {
      verdict.innerHTML = "<strong>Rejected.</strong> Every branch is stuck or ends outside the acceptance condition" +
        (f.run.truncated ? " (search bounded at stack height " + f.run.limit + ")." : ".");
    }
  } else if (ok) {
    const hits = SPEC.states.filter(q => f.active.has(q) && SPEC.accept.includes(q));
    verdict.innerHTML = "<strong>Accepted.</strong> ";
    const s = document.createElement("span");
    renderMath(s, hits.map(q => SPEC.tex[q]).join(", ") + " \\in F", hits.join(", ") + " ∈ F");
    verdict.appendChild(s);
  } else {
    verdict.innerHTML = "<strong>Rejected.</strong> " + (frameDead(f) ? "No branch survives (active set ∅)." : "No accepting state is active at the end of the input.");
  }
}

function reset() { stop(); input = $("word").value.trim().replace(/ε/g, ""); frames = [startFrame(input)]; draw(); }
function step() { if (finished(current())) return false; frames.push(nextFrame(current(), input)); draw(); return !finished(current()); }
function back() { stop(); if (frames.length > 1) { frames.pop(); draw(); } }
function play() {
  if (timer) return stop();
  if (finished(current())) reset();
  $("play").textContent = "Pause";
  timer = setInterval(() => { if (!step()) stop(); }, SPEC.kind === "tm" ? 160 : 650);
}

function init() {
  renderStaticMath();
  setupTheme();
  if (!$("word")) return;   // grammar pages have no simulator
  $("step").addEventListener("click", () => { if ($("word").value.trim() !== input) reset(); else step(); });
  $("back").addEventListener("click", back);
  $("reset").addEventListener("click", reset);
  $("play").addEventListener("click", play);
  $("word").addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); reset(); } });
  document.addEventListener("keydown", e => {
    if (e.target.tagName === "INPUT") return;
    if (e.key === "ArrowRight") { e.preventDefault(); step(); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); back(); }
    else if (e.key === " ") { e.preventDefault(); play(); }
    else if (e.key === "r") reset();
  });
  reset();
}

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
