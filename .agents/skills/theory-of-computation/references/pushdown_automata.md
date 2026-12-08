# Pushdown automata

Contents: 1 Definition and acceptance · 2 Reading a transition · 3 Design patterns · 4 Lecture machines · 5 Constructions · 6 CFG ↔ PDA · 7 Spec and simulator · 8 Solution format

## 1. Definition and acceptance (Definitions 1.5.1–1.5.3)

A PDA is a 6-tuple $P=(Q,\Sigma,\Gamma,\delta,s,F)$ with stack alphabet $\Gamma$ and
$$\delta: Q\times\Sigma_\varepsilon\times\Gamma_\varepsilon\to\mathcal P(Q\times\Gamma_\varepsilon).$$
"PDA" means nondeterministic PDA unless stated otherwise.

- A **configuration** is $(q,x,\alpha)\in Q\times\Sigma^*\times\Gamma^*$: state, unread input, stack written **top first**.
- $(p,ay,\beta\eta)\vdash_P(q,y,\gamma\eta)$ when $(q,\gamma)\in\delta(p,a,\beta)$ with $a\in\Sigma_\varepsilon$, $\beta,\gamma\in\Gamma_\varepsilon$.
- **Lecture acceptance**: $w$ is accepted iff $(s,w,\varepsilon)\vdash^*_P(p,\varepsilon,\varepsilon)$ for some $p\in F$ — input consumed, accept state, **and empty stack**. Sipser accepts on a final state regardless of stack; the two conventions recognize the same class but a given machine can accept different languages under them. State the convention whenever a machine is given.

Acceptance is existential: one accepting branch suffices. Rejection means **every** branch is stuck, ends outside $F$, or ends with a nonempty stack.

## 2. Reading a transition

The label $a,\beta\to\gamma$ on $p\to q$ means $(q,\gamma)\in\delta(p,a,\beta)$: read $a$ (or nothing if ε), require and remove $\beta$ from the top (or nothing if ε), then push $\gamma$.

| Label | Effect |
|---|---|
| $a,\varepsilon\to\gamma$ | push $\gamma$ |
| $a,\beta\to\varepsilon$ | pop $\beta$ (only if $\beta$ is on top) |
| $a,\beta\to\gamma$ | replace top $\beta$ with $\gamma$ |
| $a,\varepsilon\to\varepsilon$ | ignore the stack (an NFA edge) |
| $\varepsilon,\varepsilon\to\varepsilon$ | free state change |

Pushing a string $u_1\cdots u_\ell$ (generalized form (1.2), $\delta:\ldots\to\mathcal P(Q\times\Gamma^*)$) leaves $u_1$ on top. It adds no power: simulate it with fresh intermediate states that push $u_\ell,\ldots,u_1$ one at a time (p. 22).

There is no "is the stack empty?" test. Push a bottom marker $\$$ first; seeing $\$$ on top means the machine's own stack is empty.

## 3. Design patterns

- **Count and match**: push one symbol per $a$, pop one per $b$; pop $\$$ at the end ($0^n1^n$).
- **Scale**: for $a^{2i}b^{3i}$, push one marker per $aa$ and pop one per $bbb$ (use intermediate states), or push 3 per 2.
- **Guess the boundary**: an ε-move from "push" to "pop" state guesses the middle ($ww^R$) or the start of a block.
- **Union by branching**: an ε-branch picks which constraint to check ($i=j$ or $i=k$); each branch is an ordinary deterministic check.
- **Ignore a block**: a loop $x,\varepsilon\to\varepsilon$ skips symbols that the chosen branch does not count.
- **Inequality**: match the common part, then require at least one surplus symbol before or after popping $\$$.
- **Equal counts in any order** ($\#_a=\#_b$): stack holds the surplus symbol; push on same, pop on opposite.
- **Nonregular ≠ non-CFL**: before building, check whether the language needs two independent unbounded comparisons (e.g. $a^nb^nc^n$). If so, no PDA exists; prove it with the [CFL pumping lemma](cfl_pumping_lemma.md), and offer a Turing machine if a machine is wanted ([TMs](turing_machines.md) §5).

## 4. Lecture machines 

| Example | Language | Fixture |
|---|---|---|
| 1.5.2 | $\{0^n1^n:n\ge0\}$; $q_1$ is accepting so ε is accepted | `<skill>/examples/pda_0n1n.json` |
| 1.5.3 | $\{a^ib^jc^k: i=j\text{ or }i=k\}$; push $a$'s, branch | test fixture `pda_aibjck_i_eq_j_or_k` |
| 1.5.5 | $\{ww^R: w\in\{0,1\}^*\}$; guess the middle | test fixture `pda_wwr` |
| 1.5.11 | CFG $S\to0S1\mid\varepsilon$ converted by Theorem 1.5.3 | `toc.py cfg-to-pda` on `S -> 0S1 | ε` |
| 1.5.12 | CFG $S\to aS\mid aA,\ A\to aAb\mid\varepsilon$ converted | `toc.py cfg-to-pda` on the grammar |

Example 1.5.4 ($i=j$ or $j=k$) makes the $b$'s the pivot: one branch pushes $a$'s and matches $b$'s, the other ignores $a$'s, pushes $b$'s and matches $c$'s.

Example trace (1.5.2, input $0^21^2$):
$(q_1,0011,\varepsilon)\vdash(q_2,0011,\$)\vdash(q_2,011,0\$)\vdash(q_2,11,00\$)\vdash(q_3,1,0\$)\vdash(q_3,\varepsilon,\$)\vdash(q_4,\varepsilon,\varepsilon)$.

## 5. Constructions

- **NFA/DFA → PDA**: relabel each edge $a$ as $a,\varepsilon\to\varepsilon$; the stack stays empty, so the lecture's empty-stack condition is automatic.
- **CFL ∩ regular** (Theorem 1.5.1): states $Q_1\times Q_2$, stack $\Gamma_1$, start $(s_1,s_2)$, $F=F_1\times F_2$. For $a\ne\varepsilon$: $((p_1,\delta_2(q_2,a)),\gamma)\in\delta((q_1,q_2),a,\beta)$ when $(p_1,\gamma)\in\delta_1(q_1,a,\beta)$. For $a=\varepsilon$ the DFA component stays put. Two PDAs cannot run in parallel this way: they would need two stacks (Exercise 1.5.6).
- **Union** (Theorem 1.5.2): fresh start $s$ with $\varepsilon,\varepsilon\to\varepsilon$ to $s_1$ and $s_2$; disjoint state sets; $\Gamma=\Gamma_1\cup\Gamma_2$, $F=F_1\cup F_2$.
- **Concatenation** (left as exercise): rename so $Q_1\cap Q_2=\emptyset$ and pick a fresh marker $\#$. New start $s\xrightarrow{\varepsilon,\varepsilon\to\#}s_1$; for each $f\in F_1$ add $f\xrightarrow{\varepsilon,\#\to\varepsilon}s_2$; $F=F_2$. The marker forces $P_1$ to finish with its own stack empty before $P_2$ starts, matching the lecture's acceptance convention.
- **Star** (left as exercise): fresh accepting states $s$ (start) and $t$, fresh marker $\#$: $s\xrightarrow{\varepsilon,\varepsilon\to\#}s_1$, $f\xrightarrow{\varepsilon,\#\to\varepsilon}t$ for $f\in F_1$, $t\xrightarrow{\varepsilon,\varepsilon\to\#}s_1$; $F=\{s,t\}$. Without the marker, leftover symbols from one iteration could be popped by the next.
- **Reversal** (Exercise 1.5.9): under the lecture convention every accepting run starts and ends with an empty stack, so run $P$ backwards. New start $s'$ with $s'\xrightarrow{\varepsilon,\varepsilon\to\varepsilon}f$ for each $f\in F$; each rule $(q,\gamma)\in\delta(p,a,\beta)$ becomes $(p,\beta)\in\delta'(q,a,\gamma)$ (reverse the edge, swap pop and push); $F'=\{s\}$. Requires single-symbol moves (split generalized pushes first). Under Sipser's convention first make $P$ empty its stack before accepting. Alternative: reverse every right-hand side of a CFG and apply Theorem 1.5.3.

Render both input machines and the combined machine for a binary construction, as with finite automata.

## 6. CFG ↔ PDA

**CFG → PDA** (Theorem 1.5.3): $Q=\{p,q,r\}$, $\Gamma=\mathcal V\cup\Sigma\cup\{\$\}$ ($\$\notin\mathcal V$), $s=p$, $F=\{r\}$:

1. Type 1: $((p,\varepsilon,\varepsilon),(q,S\$))$ — push the start variable over the marker.
2. Type 2: $((q,\varepsilon,A),(q,\omega))$ for each rule $A\to\omega$ — nondeterministically expand the top variable.
3. Type 3: $((q,\sigma,\sigma),(q,\varepsilon))$ for each $\sigma\in\Sigma$ — match a terminal on top.
4. Type 4: $((q,\varepsilon,\$),(r,\varepsilon))$ — accept.

Accepting runs mirror leftmost derivations: the stack holds the unmatched suffix of the current sentential form. `toc.py cfg-to-pda --grammar G.cfg --out toc-out/G/G_pda.json` builds this machine with test cases labelled from the grammar; render it as usual.

**PDA → CFG** (Theorem 1.5.4): the notes omit the construction. If asked, use Sipser's $A_{pq}$ grammar as an explicitly labelled extension: normalize to one accept state, empty stack on acceptance, and every transition either pushes or pops exactly one symbol; then $A_{pq}\to aA_{rs}b$ for matching push/pop pairs, $A_{pq}\to A_{pr}A_{rq}$, and $A_{pp}\to\varepsilon$.

## 7. Spec and simulator

Use `"type": "pda"`, a `stack_alphabet`, and `delta` rows `[read, pop, push, target]` (see [tools](tools.md)). Several rules between the same two states render as stacked labels, like the lecture's diagrams. The simulator explores every branch breadth-first, shows all reachable configurations $(q,x,\alpha)$ after each input symbol, and prints one accepting witness trace. Because ε-pushes can grow the stack forever, the search keeps stacks within a bound (default $16+2|w|$) and reports when the bound cut the search; a rejection under a cut is only a rejection within the bound — then reason about the machine directly.

## 8. Solution format for a PDA construction

1. Strategy: what the stack stores and what each state means (e.g. "$q_2$: reading $a$'s; stack $=a^k\$$").
2. Generated interactive diagram with test cases covering ε, members, and near-miss non-members.
3. The 6-tuple and the acceptance convention.
4. Transition table indexed by state, input symbol in $\Sigma_\varepsilon$, and stack top in $\Gamma_\varepsilon$, with set-valued entries (list only non-∅ entries if the full table is large, and say so).
5. Configuration traces: an accepting witness with the stack shown, and an all-branches argument for a rejected string.
6. Correctness argument when proving: an invariant relating state, consumed prefix, and stack contents, plus why every accepted string is in $L$ and every string in $L$ has an accepting branch.
