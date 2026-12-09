# Turing machines, decidability, and recognizability

Contents: 1 Definition and the two start conventions · 2 Reading diagrams and configurations · 3 Building blocks · 4 Computing functions · 5 Designing deciders · 6 Decidable vs recognizable · 7 Variants · 8 Tool usage · 9 Solution formats

## 1. Definition and the two start conventions

A (deterministic, single-tape) Turing machine is a 6-tuple $M=(Q,\Sigma,\Gamma,\delta,q_0,H)$ (Definition 1.1.1):
$\Sigma$ input symbols with $\#\notin\Sigma$; $\Gamma\supseteq\Sigma\cup\{\#\}$ tape symbols; $q_0$ start; $H\subseteq Q$ halting states; and
$$\delta: Q\times\Gamma\to Q\times\Gamma\times\{L,R,S\}.$$

- The tape is infinite to the **right** only. A left move on the leftmost square leaves the head where it is. There is no special left-end marker; the first blank acts as one.
- $\delta$ is a total function, so the machine is deterministic. Once it is in a halting state, it does nothing more (Remark 1.1.1).
- $S$ ("stay put") is not in Sipser's definition and adds no power: replace it with $R$ then $L$.

The notes use two start configurations. Use the right one for the task:

| Version | Start | Halting | What matters at the end |
|---|---|---|---|
| **Computing** (§1.1) | $(q_0,\#\omega\underline{\#})$: the head is on the blank **after** $\omega$ | any $h\in H$ | the tape: output $y$ when it reads $\#y\underline{\#}$ |
| **Deciding** (§1.2, Definition 1.2.1) | $(q_0,\underline{\#}\omega)$: the head is on the **leftmost** square | $H=\{q_{acc},q_{rej}\}$, $q_{acc}\ne q_{rej}$ | which of the two states it reaches |

Building blocks state their own start tapes (e.g. $R_\#$ starts at $\underline{\#}\omega\#$ and $SH_L$ at $\#\#\omega\underline{\#}$).

## 2. Reading diagrams and configurations

| Label | Meaning |
|---|---|
| $\sigma\to Y$ | read $\sigma$, keep it, move $Y\in\{L,R,S\}$ |
| $\sigma,\sigma'\to Y$ | either symbol, kept, move $Y$ |
| $\sigma\to\sigma',Y$ | read $\sigma$, **write** $\sigma'$, move $Y$ |
| $\sigma,\sigma'\to\sigma'',Y$ | either symbol, replaced by $\sigma''$, move $Y$ |

- A **configuration** $(q,xy)$ means state $q$, tape $xy$, with the head on the first symbol of $y$. It is written with that symbol underlined, e.g. $(q_3,\#ba\underline{b}bbb)$, and trailing blanks are omitted (Definition 1.1.2, Remark 1.1.3).
- **Yields** (Definition 1.1.3): $\delta(q_i,b)=(q_j,c,L)$ turns $(q_i,xa\underline{b}y)$ into $(q_j,x\underline{a}cy)$. $R$ and $S$ work the same way, moving the head right or leaving it.
- Halting configurations are $(h,\#x\underline{b}y)$ with $h\in H$.
- Some edges never contribute to a computation (Remark 1.1.10, shown in blue in the notes). They exist only so that $\delta$ is total.

In the decider diagrams the notes draw $q_{acc}$ and $q_{rej}$ as plain circles, not double circles.

The notes draw every move into $q_{rej}$. When those edges would swamp a large decider, set `"hide_reject": true` in the spec: the diagram then leaves them out and its caption states that every pair without an edge goes to $q_{rej}$, while the δ-table stays complete.

## 3. Building blocks (§1.1)

| Machine | Effect | Idea |
|---|---|---|
| $L_\#$ | $\#\omega\underline{\#}\to\underline{\#}\omega\#$ | step left once, then keep moving left over $a,b$ until a blank |
| $R_\#$ | $\underline{\#}\omega\#\to\#\omega\underline{\#}$ | the mirror image of $L_\#$ |
| $L_\#^2$, $R_\#^2$ | apply twice | cross one blank-separated block, then the next |
| $SH_R$ | $\#\omega\underline{\#}\to\#\#\omega\underline{\#}$ | from the right end, move each symbol one square right |
| $SH_L$ | $\#\#\omega\underline{\#}\to\#\omega\underline{\#}$ | go to the left end, then move each symbol one square left |
| Copy | $\#\omega\underline{\#}\to\#\omega\#\omega\underline{\#}$ | mark a symbol with $\#$, carry it to the end, restore it, repeat |

**Remembering a symbol.** The machine has no memory except its state. To carry a symbol $\sigma$ somewhere else, branch into a separate path of states for each value of $\sigma$. $SH_R$ does this with $q_2$ for $a$ and $q_3$ for $b$; Copy does it with $q_3\ldots q_6$ for $a$ and $q_7\ldots q_{10}$ for $b$.

**Block diagrams** (the rounded boxes in the notes) compose machines. Write them first, trace them on a short input, and only then expand each box into states (Exercises 1.1.6, 1.1.9, 1.1.12).

## 4. Computing functions

- **Output** (Definition 1.1.4): if $(q_0,\#\omega\underline{\#})\vdash^*(h,\#y\underline{\#})$ then $M(\omega)=y$. It is defined only when $M$ halts.
- $M$ **computes** $f$ when $M(\omega)=f(\omega)$ for every $\omega$ (Definition 1.1.5). $f$ is **recursive** when some TM computes it (Definition 1.1.6).
- **Numeric functions** (Definition 1.1.7): numbers are written in binary without leading zeros, $\omega_i\in\{0\}\cup1\{0,1\}^*$, and multiple arguments are separated by `;`. $M$ computes $f$ when $\mathrm{dec}(M(\omega_1;\ldots;\omega_k))=f(\mathrm{dec}(\omega_1),\ldots)$. The leading-zero restriction gives each number exactly one encoding (Exercise 1.1.11).
- **Successor** $n\mapsto n+1$: add 1 from the right with a carry ($1\to0$ moving left, then the first $0\to1$). If every bit was $1$, the result needs one extra square. The notes handle this with $SH_R$ first, so there is room on the left. The bundled fixture `tm_successor` instead rewrites $0\cdots0$ as $10\cdots0$ and appends a $0$.
- For Exercise 1.1.14, use the blocks: $f(\omega)=\omega b$ writes at the right end; $a\omega$ uses $SH_R$ and then writes at the left; $\omega\omega$ is Copy followed by $SH_L$ to close the gap.

## 5. Designing deciders

Start at $(q_0,\underline{\#}\omega)$, so the first move is almost always $\#\to R$.

1. **Regular languages:** scan left to right, always moving $R$, and simulate a DFA. On the blank after the input, go to $q_{acc}$ or $q_{rej}$. Examples: contains $a$, contains $101$, even number of $0$s (p. 15). This answers Exercise 1.2.5 (DFA → TM).
2. **Mark and match:** for $a^nb^n$, each pass replaces one $a$ and one $b$ with a fresh symbol $\$\notin\Sigma$, then returns left with an $L_\#$ loop. Reject when the order is wrong or one kind runs out; accept when only $\$$'s remain. $a^nb^nc^n$ marks one of each per pass. #a = #b marks one $a$ with one $b$ in either order (p. 23).
3. **Halving:** for $0^{2^k}$, each pass crosses off every other $0$; reject if an odd number $>1$ remain; accept when exactly one is left (p. 20).
   The same idea with thirds decides $a^{3^k}$: keep one $a$ in every three, reject when a pass sees a count $\not\equiv 0 \pmod 3$ (other than exactly one $a$), accept when exactly one is left (Ex 1.2.9 #11).
   **Check the shape first:** for $a^mb^mc^nd^m$ or $a^nb^nc^nd^n$, one left-to-right DFA pass verifies $a^*b^*c^*d^*$; the marking passes may then skip mixed symbols freely.
4. **Several tapes:** for $\{\omega\omega\}$, copy the input to tape 2, find the midpoint, copy the first half to tape 3, then compare tapes 2 and 3 symbol by symbol (pp. 24–26). For a single tape, mark the leftmost unmarked symbol as $A/B$ and the rightmost as $X/Y$ until they meet (meeting on an $A/B$ means odd length), then cross off matching pairs with $\$$. $\omega\tilde\omega$ is the same with the comparison flipped. For $\omega\omega\omega$, mark one symbol on the left and two on the right per round (splitting off the first third), halve the right block the same way, then compare the three thirds (Ex 1.2.9 #7, #8, #10). With a separator, as in $\omega c\omega$, no middle-finding is needed: carry each symbol of the first part across the $c$.

Always state what each state does and what the tape holds after each pass. That invariant is the correctness argument. A decider must halt on **every** input: check that each pass marks at least one symbol, so the number of passes is bounded.

## 6. Decidable vs recognizable

- **Accepting** means reaching $q_{acc}$; **rejecting** means reaching $q_{rej}$ (Definitions 1.2.2–1.2.3). On a given input a machine may also run forever (Remark 1.2.4).
- **Turing-decidable** (recursive): some TM decides $L$, i.e. halts on every input, accepting exactly the members (Definition 1.2.4).
- **Turing-recognizable** (recursively enumerable, semi-decidable): some TM accepts exactly $L$; on non-members it may reject **or loop** (Definitions 1.2.5–1.2.6). Every decidable language is recognizable.
- p. 21 example: $q_0\xrightarrow{\#\to R}q_1$, a loop $b,\#\to R$ on $q_1$, and $q_1\xrightarrow{a\to R}q_{acc}$. This recognizes "contains an $a$" but runs forever on words without one. So the same language has a decider and a non-decider.
- **Complement** (Theorem 1.2.1): swapping $q_{acc}$ and $q_{rej}$ turns a *decider* for $L$ into a decider for $\overline L$. This does **not** work for recognizers, because a looping run stays looping after the swap.
- The halting problem is mentioned as recognizable but not decidable. The notes do not prove this; label any proof you give as an extension.

Hierarchy: regular ⊊ context-free ⊊ decidable ⊊ recognizable. Every CFL is decidable (p. 15, footnote 6).

## 7. Variants (§1.2.1)

| Variant | δ | Power |
|---|---|---|
| $k$-tape | $(Q\setminus H)\times\Gamma^k\to Q\times\Gamma^k\times\{L,R,S\}^k$; input on tape 1, other tapes blank, every head on its leftmost square | same as one tape (Theorem 1.2.2, Corollary 1.2.3) |
| Nondeterministic | $(Q\setminus H)\times\Gamma\to\mathcal P(Q\times\Gamma\times\{L,R,S\})$ | same (Theorem 1.2.4, Corollary 1.2.5) |
| Two-way infinite tape | the head can move left without limit | same |
| Multi-head | several heads on one tape | same |
| Random access | registers that hold tape addresses | same, with polynomial overhead |

Multi-tape labels in the notes are $\sigma\xrightarrow{(i)}\ldots$, one line per tape $i$. Use multi-tape machines to make a design simpler; the equivalence theorems let you do so without losing generality. Exercise 1.2.6 asks for a TM from a DPDA, but DPDAs are not defined in these notes (CFL notes, footnote 9 cites "Section ??").

## 8. Tool usage

Use `"type": "tm"` with `"mode": "decide"` or `"compute"` (see [tools](tools.md)). `delta` rows are `[read(s), write or "", move, target]`, or strings such as `"a,b -> R q1"` and `"a -> $,R q2"`.

- `render` checks determinism and the declared tape alphabet. It warns about undefined pairs: the simulator treats a reachable undefined pair as an implicit reject for a decider, and as a crash for a computing machine.
- Tests:
  - deciders: `"accept"` / `"reject"` lists;
  - recognizers that should run forever: `"loop"`;
  - functions: `"outputs"` (input → $y$ with final tape $\#y\underline{\#}$);
  - building blocks: `"configs"` (input → final tape with the head in brackets, e.g. `"##ab[#]"`).
- A run stops as **loop** when a configuration repeats exactly (it provably never halts), or as **limit** at `step_limit` (default 20000), which only *suggests* looping. A machine that runs forever while moving right never repeats a configuration, so it ends with **limit**.
- Pages show the tape with the head marked, one configuration per Step, and a verdict (accepted / rejected / output / loops / no halt yet).

Lecture machines (all checked by simulation): `tests/fixtures/turing/` — `L_hash`, `R_hash`, `SH_R`, `SH_L`, `copy`, `has_a`, `has_101`, `even_zeros`, `anbn`, `anbncn`, `pow2`, `eq_ab`, `has_a_recognizer`, `successor`.

## 9. Solution formats

- **Decider/recognizer:** the strategy in two or three sentences, and the tape invariant after each pass. Then the diagram link, the 6-tuple with $H=\{q_{acc},q_{rej}\}$, the $\delta$ table from the report, and traces for one accepted and one rejected word. Finish with why it halts on every input (deciders), or what happens on non-members (recognizers).
- **Computing machine:** the block diagram, the expanded diagram, the start and end tapes, the δ table, and one full trace ending in $\#y\underline{\#}$.
- **Theory questions** (decidable vs recognizable, complement, variants): cite the definition or theorem and give a concrete machine or counterexample. No diagram is needed unless one is requested.
