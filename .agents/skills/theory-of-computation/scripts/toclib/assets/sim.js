// Pure simulator core (no DOM). Expects a global SPEC from toclib.simulate.js_data().
// The self-test runs this file in Node against every fixture's test cases.

function closureFA(states) {
  const out = new Set(states), todo = Array.from(states);
  while (todo.length) {
    const q = todo.pop(), row = SPEC.delta[q] || {};
    for (const nxt of (row["ε"] || [])) if (!out.has(nxt)) { out.add(nxt); todo.push(nxt); }
  }
  return out;
}

function stepFA(active, sym) {
  const direct = new Set();
  for (const q of active) for (const t of ((SPEC.delta[q] || {})[sym] || [])) direct.add(t);
  return closureFA(direct);
}

// ---- PDA: breadth-first search over configurations (state, pos, stack top-first) ----
function pdaLimit(input) {
  return SPEC.stack_limit || (SPEC.stack_limit_base + SPEC.stack_limit_per_symbol * input.length);
}

function pdaMoves(run, idx, reading) {
  const n = run.nodes[idx], out = [];
  for (const r of SPEC.rules) {
    if (r.from !== n.state || (r.read !== "") !== reading) continue;
    if (reading && (n.pos >= run.input.length || run.input[n.pos] !== r.read)) continue;
    const k = r.pop.length;
    if (k > n.stack.length) continue;
    let match = true;
    for (let i = 0; i < k; i++) if (n.stack[i] !== r.pop[i]) { match = false; break; }
    if (!match) continue;
    const stack = r.push.concat(n.stack.slice(k));
    if (stack.length > run.limit) { run.truncated = true; continue; }
    out.push({ state: r.to, pos: n.pos + (reading ? 1 : 0), stack, parent: idx });
  }
  return out;
}

function pdaKey(n) { return n.state + "\u0001" + n.pos + "\u0001" + n.stack.join("\u0002"); }

function pdaClose(run, ids) {
  const seen = new Set(ids.map(i => pdaKey(run.nodes[i])));
  const out = ids.slice(), todo = ids.slice();
  while (todo.length) {
    for (const node of pdaMoves(run, todo.pop(), false)) {
      const key = pdaKey(node);
      if (seen.has(key)) continue;
      if (run.nodes.length >= SPEC.max_configs) { run.truncated = true; return out; }
      seen.add(key); run.nodes.push(node); out.push(run.nodes.length - 1); todo.push(run.nodes.length - 1);
    }
  }
  return out;
}

function pdaNodeAccepts(n, input) {
  if (n.pos !== input.length) return false;
  const fin = SPEC.accept.includes(n.state), empty = n.stack.length === 0;
  if (SPEC.acceptance === "final_state") return fin;
  if (SPEC.acceptance === "empty_stack") return empty;
  return fin && empty;
}


// ---- Turing machine (deterministic, single tape; lecture conventions) ----
function tmKey(c) { let t = c.tape.join(""); while (t.endsWith(SPEC.blank)) t = t.slice(0, -1); return c.state + "\u0001" + c.head + "\u0001" + t; }
function tmStatus(c) {
  if (SPEC.halting.includes(c.state)) return SPEC.mode === "decide" ? (c.state === SPEC.accept_state ? "accept" : "reject") : "halt";
  return null;
}
function tmStart(input) {
  let tape = [SPEC.blank].concat(Array.from(input)), head = 0;
  if (SPEC.start_tape) {
    tape = Array.from(SPEC.start_tape.replace("{w}", input));
    const h = SPEC.start_head;
    head = (h === null || h === undefined || h === "last") ? tape.length - 1 : h === "first" ? 0 : Number(h);
  } else if (SPEC.mode === "compute") { tape.push(SPEC.blank); head = input.length + 1; }
  const c = { state: SPEC.start, tape, head, steps: 0, seen: new Map(), status: null };
  c.seen.set(tmKey(c), 0);
  c.status = tmStatus(c);
  return c;
}
function tmNext(c) {
  if (c.status) return c;
  if (c.steps >= SPEC.step_limit) return Object.assign({}, c, { status: "limit" });
  const tape = c.tape.slice();
  while (c.head >= tape.length) tape.push(SPEC.blank);
  const rule = SPEC.tm[c.state + "\u0001" + tape[c.head]];
  if (!rule) return Object.assign({}, c, { tape, status: "stuck" });
  const [w, mv, to] = rule;
  tape[c.head] = w;
  let head = mv === "L" ? Math.max(0, c.head - 1) : mv === "R" ? c.head + 1 : c.head;
  if (head >= tape.length) tape.push(SPEC.blank);
  const n = { state: to, tape, head, steps: c.steps + 1, seen: c.seen, status: null };
  n.status = tmStatus(n);
  if (!n.status) {
    const k = tmKey(n), prev = c.seen.get(k);
    if (prev !== undefined && prev < n.steps) n.status = "loop"; else c.seen.set(k, n.steps);
  }
  return n;
}
function tmFinal(input) {
  let c = tmStart(input);
  while (!c.status) c = tmNext(c);
  return { state: c.state, status: c.status, tape: c.tape.join(""), head: c.head };
}
function tmOutput(c) {
  if (c.head < 1) return null;
  const t = c.tape.slice();
  while (t.length < c.head + 2) t.push(SPEC.blank);
  if (t[0] !== SPEC.blank || t[c.head] !== SPEC.blank || t.slice(c.head).some(x => x !== SPEC.blank)) return null;
  const y = t.slice(1, c.head);
  return y.includes(SPEC.blank) ? null : y.join("");
}

// ---- Uniform frame interface used by the UI ----
function startFrame(input) {
  if (SPEC.kind === "tm") return tmStart(input);
  if (SPEC.kind !== "pda") return { pos: 0, active: closureFA([SPEC.start]) };
  const run = { input, limit: pdaLimit(input), nodes: [{ state: SPEC.start, pos: 0, stack: [], parent: -1 }], truncated: false };
  return { run, pos: 0, ids: pdaClose(run, [0]) };
}

function nextFrame(frame, input) {
  if (SPEC.kind === "tm") return tmNext(frame);
  if (SPEC.kind !== "pda") return { pos: frame.pos + 1, active: stepFA(frame.active, input[frame.pos]) };
  const run = frame.run, seen = new Set(), next = [];
  for (const i of frame.ids) {
    for (const node of pdaMoves(run, i, true)) {
      const key = pdaKey(node);
      if (!seen.has(key)) { seen.add(key); run.nodes.push(node); next.push(run.nodes.length - 1); }
    }
  }
  return { run, pos: frame.pos + 1, ids: pdaClose(run, next) };
}

function frameDead(frame) { if (SPEC.kind === "tm") return frame.status !== null; return SPEC.kind === "pda" ? frame.ids.length === 0 : frame.active.size === 0; }

function frameStates(frame) {
  if (SPEC.kind === "tm") return new Set([frame.state]);
  return SPEC.kind === "pda" ? new Set(frame.ids.map(i => frame.run.nodes[i].state)) : frame.active;
}

function acceptingNode(frame, input) {
  if (frame.pos !== input.length) return null;
  const hit = frame.ids.find(i => pdaNodeAccepts(frame.run.nodes[i], input));
  return hit === undefined ? null : hit;
}

function frameAccepts(frame, input) {
  if (SPEC.kind === "tm") return frame.status === "accept";
  if (frame.pos !== input.length) return false;
  if (SPEC.kind === "pda") return acceptingNode(frame, input) !== null;
  return Array.from(frame.active).some(q => SPEC.accept.includes(q));
}

function witness(frame, input) {
  const chain = [];
  for (let i = acceptingNode(frame, input); i !== null && i >= 0; i = frame.run.nodes[i].parent) chain.push(frame.run.nodes[i]);
  return chain.reverse();
}

function accepts(input) {
  if (SPEC.kind === "tm") {
    let c = tmStart(input);
    while (!c.status) c = tmNext(c);
    return { accepted: c.status === "accept", status: c.status, output: c.status === "halt" ? tmOutput(c) : null, truncated: false };
  }
  let f = startFrame(input);
  while (f.pos < input.length && !frameDead(f)) f = nextFrame(f, input);
  return { accepted: frameAccepts(f, input), truncated: SPEC.kind === "pda" ? f.run.truncated : false };
}
