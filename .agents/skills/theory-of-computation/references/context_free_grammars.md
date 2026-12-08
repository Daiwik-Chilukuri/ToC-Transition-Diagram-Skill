# Context-free grammars, parse trees, ambiguity, and regular grammars

Contents: 1 Definitions · 2 Designing grammars · 3 Correctness proofs · 4 Parse trees and leftmost derivations · 5 Ambiguity · 6 Regular grammars ↔ NFAs · 7 Closure facts · 8 Checking with `toc.py` · 9 Solution format

## 1. Definitions (Definitions 1.1.1–1.1.5)

A CFG is a quadruple $G=(\mathcal V,\Sigma,R,S)$: finite variables $\mathcal V$, terminals $\Sigma$ with $\mathcal V\cap\Sigma=\emptyset$, rules $R\subseteq \mathcal V\times(\mathcal V\cup\Sigma)^*$, start $S\in\mathcal V$. Write $A\to\omega$ for $(A,\omega)$ and $A\to\omega_1\mid\cdots\mid\omega_\ell$ for alternatives.

- $uAv \Rightarrow_G u\omega v$ when $A\to\omega\in R$ (one step, any occurrence of $A$).
- $u\Rightarrow_G^* v$: $u=v$ or a finite chain of steps.
- $\mathcal L(G)=\{\omega\in\Sigma^*: S\Rightarrow^*_G\omega\}$; $L$ is context-free if $L=\mathcal L(G)$ for some CFG.
- "Context-free": a variable is rewritten regardless of the strings around it.

$\mathcal L(G)=\emptyset$ when $S$ derives no terminal string (e.g. $R=\{S\to S\}$ or $R=\emptyset$). ε is the empty string: a rule $A\to\varepsilon$ erases $A$; ε is never a terminal.

## 2. Designing grammars

Decompose the target with closure (Theorem 1.3.1), design small pieces, then combine with a **fresh** start variable and **disjoint** variable sets:

| Operation | New rules |
|---|---|
| $\mathcal L(G_1)\cup\mathcal L(G_2)$ | $S\to S_1\mid S_2$ |
| $\mathcal L(G_1)\mathcal L(G_2)$ | $S\to S_1S_2$ |
| $\mathcal L(G_1)^*$ | $S\to\varepsilon\mid SS_1$ |
| $\mathcal L(G_1)^R$ | reverse every right-hand side |

Reusable patterns (each checked with `toc.py compare` up to length 9):

| Language over $\{a,b\}$ unless stated | Grammar | Idea |
|---|---|---|
| $\{a^nb^n\}$ | $S\to aSb\mid\varepsilon$ | matched outer pair per step |
| $\{a^{2i}b^{3i}\}$ | $S\to aaSbbb\mid\varepsilon$ | fixed block per step |
| $\{a^ib^j: i\ne j\}$ | $S\to A\mid B,\ A\to aA\mid aT,\ B\to Bb\mid Tb,\ T\to aTb\mid\varepsilon$ | union of "more a" and "more b" around a matched core |
| $\{a^mb^mc^n\}$ | $S\to S_1S_2,\ S_1\to aS_1b\mid\varepsilon,\ S_2\to cS_2\mid\varepsilon$ | concatenation |
| $\{a^ib^jc^k: i=j\text{ or } j=k\}$ | $S\to XC\mid AY,\ X\to aXb\mid\varepsilon,\ C\to cC\mid\varepsilon,\ A\to aA\mid\varepsilon,\ Y\to bYc\mid\varepsilon$ | union; inherently ambiguous (p. 13) |
| palindromes | $S\to aSa\mid bSb\mid a\mid b\mid\varepsilon$ | match the outermost pair |
| $\{ww^R\}$ | $S\to aSa\mid bSb\mid\varepsilon$ | even palindromes |
| $\{w^R\tilde w\}$ ($\tilde w$ swaps a/b) | $S\to aSb\mid bSa\mid\varepsilon$ | outer pair is a symbol and its swap |
| non-palindromes | $S\to aSa\mid bSb\mid aXb\mid bXa,\ X\to aX\mid bX\mid\varepsilon$ | equal outside, first mismatch, anything inside |
| $\#_a=\#_b$ | $S\to aSbS\mid bSaS\mid\varepsilon$ | split at the first return to balance (ambiguous: $abab$) |
| $\#_a\ne\#_b$ | $S\to M\mid N,\ M\to EaE\mid EaM,\ N\to EbE\mid EbN$, $E$ the $\#_a=\#_b$ grammar | surplus symbols between balanced blocks |
| $\{a,b\}^*\setminus\{a^nb^n\}$ | $S\to N\mid A\mid B$, $N\to XbaX$, $X\to aX\mid bX\mid\varepsilon$, $A,B,T$ as in $i\ne j$ | not of form $a^*b^*$, or unequal counts |

Use closure facts when only membership in the CFL class is asked: e.g. Example 1.3.2 writes $\{a,b\}^*\setminus\{a^nb^n\}$ as a regular language union a CFL.

## 3. Correctness proofs

Prove $\mathcal L(G)=L$ in both directions; tests from `toc.py` are sanity checks only.

- **Soundness** ($\mathcal L(G)\subseteq L$): induction on derivation length or structural induction on parse trees. Give each variable an invariant, e.g. "$T\Rightarrow^*w$ iff $w=a^kb^k$"; show every rule preserves the invariants.
- **Completeness** ($L\subseteq\mathcal L(G)$): strong induction on $|w|$; decompose $w\in L$ exactly as the rules do (outermost pair, first return to balance, first mismatch, and so on).

## 4. Parse trees and leftmost derivations

A parse tree has root $S$, internal nodes labelled by variables whose children spell a right-hand side, and leaves labelled by terminals or ε. Its **yield** is the left-to-right leaf string with ε removed. Different derivations can share one tree; a **leftmost derivation** rewrites the leftmost variable each step and corresponds one-to-one with parse trees. Restricting to leftmost derivations does not change the language (Exercise 1.4.1): every parse tree yields a leftmost derivation.

Render trees with `toc.py derive --out` (italic variables, monospace terminals, grey ε), matching the lecture's figures.

## 5. Ambiguity (Definitions 1.4.1–1.4.2)

A string is derived ambiguously when it has two distinct leftmost derivations (equivalently two parse trees); a grammar is ambiguous when some string is. Examples:

- $G_4: E\to E+E\mid E\times E\mid(E)\mid a$ — $a+a\times a$ has two trees (p. 12; evaluation order differs).
- $G_3: E\to E+T\mid T,\ T\to T\times F\mid F,\ F\to(E)\mid a$ — same language, unambiguous: one variable per precedence level, left recursion for left associativity.
- $G_2: S\to SS\mid(S)\mid\varepsilon$ — $(())()$ has several trees; $S\Rightarrow SS\Rightarrow S$ is a cycle, so infinitely many.
- $\{a^ib^jc^k: i=j\text{ or }j=k\}$ is **inherently ambiguous**: every grammar for it is ambiguous (stated, not proved, in the notes).

To show ambiguity, exhibit one string and two distinct leftmost derivations or trees. To argue unambiguity, prove each string forces every rule choice (e.g. by unique decomposition); a finite search with no ambiguous string is not a proof. Removing ambiguity changes the grammar, not the language — confirm with `compare --grammar2`.

## 6. Regular grammars ↔ NFAs (Section 1.2)

**Right regular** (Definition 1.2.1): every rule is $A\to bB$ or $A\to b$ with $b\in\Sigma\cup\{\varepsilon\}$; left regular symmetrically. A grammar is **linear** when each right-hand side has at most one variable; regular ⊊ linear ⊊ context-free (e.g. $S\to aSb\mid\varepsilon$ is linear but nonregular).

- **NFA → grammar** (Lemma 1.2.2): $\mathcal V=Q$, $S=s$, $R=\{q\to\sigma p: p\in\delta(q,\sigma)\}\cup\{q\to\varepsilon: q\in F\}$. A DFA gives $q\to\sigma\,\delta(q,\sigma)$. A trap state becomes an unproductive variable (harmless; may be removed).
- **Right-regular grammar → NFA** (Lemma 1.2.3): $Q=\mathcal V\cup\{f\}$ with fresh $f$, $s=S$, $F=\{f\}$, $B\in\delta(A,\sigma)$ for $A\to\sigma B$, and $f\in\delta(A,\sigma)$ for $A\to\sigma$ ($\sigma\in\Sigma_\varepsilon$, so $A\to\varepsilon$ and $A\to B$ give ε-edges). The result has ≥ 2 states and a single final state; it is a DFA only when every $(A,\sigma)$ has exactly one rule, there are no ε-rules or unit rules, and $f$ is completed with a trap (Exercise 1.2.4).
- Example (p. 7): $S\to aS\mid A,\ A\to bA\mid\varepsilon$ gives $S\xrightarrow{a}S$, $S\xrightarrow{\varepsilon}A$, $A\xrightarrow{b}A$, $A\xrightarrow{\varepsilon}f$.
- A rule $A\to abB$ is not in lecture form: split it as $A\to aA',\ A'\to bB$ before converting.

Commands: `toc.py fa-to-cfg M.json`, `toc.py cfg-to-nfa --grammar G.cfg --out N.json`.

## 7. Closure facts

- CFLs are closed under union, concatenation, star, reversal (Theorem 1.3.1), and intersection with a regular language (Theorem 1.5.1, product of a PDA and a DFA).
- CFLs are **not** closed under intersection or complement: $\{a^nb^nc^m\}\cap\{a^mb^nc^n\}=\{a^nb^nc^n\}$, which is not context-free (Example 1.6.1; Example 1.6.4 gives both counterexamples). For proofs that a language is not context-free, see [CFL pumping](cfl_pumping_lemma.md). Do not "prove" a language context-free by intersecting two CFLs.
- Every regular language is context-free (regular grammars are CFGs). Use $L_1\cap\overline{L_2}$ with $L_2$ regular for constraints like "equal $a$'s and $b$'s and avoids substring $abaa$" (Example 1.5.7).

## 8. Checking with `toc.py`

Grammar text format: `S -> 0S1 | ε` per line; first left side is the start variable; uppercase letters are variables; multi-character variable names (`S1`) are matched before single characters. JSON grammars may add `test_cases`.

```bash
python <skill>/scripts/toc.py check     --grammar G.cfg            # validate, classify, list short strings
python <skill>/scripts/toc.py compare   --grammar G.cfg --predicate "w.count('a') == w.count('b')" --max-len 8
python <skill>/scripts/toc.py derive    --grammar G.cfg --input aabb --trees 2 --out toc-out/G/tree.html
python <skill>/scripts/toc.py ambiguity --grammar G.cfg --max-len 7 --out toc-out/G/ambiguity.html
python <skill>/scripts/toc.py cfg-to-pda --grammar G.cfg --out toc-out/G/G_pda.json   # then render it
```

`check` warns about unproductive or unreachable variables and derivation cycles $A\Rightarrow^+A$. `compare` exits 1 with the shortest counterexamples when the languages differ; write the predicate from the problem statement, independently of the grammar.

## 9. Solution format for a grammar design

1. Language restatement and decomposition (which closure steps, which pattern).
2. The quadruple $G=(\mathcal V,\Sigma,R,S)$ and the rules, one line per variable.
3. Meaning of each variable (what it derives).
4. A leftmost derivation and parse tree for a representative string; show why a representative non-member cannot be derived.
5. Correctness argument (soundness and completeness) at the depth requested.
6. Verification: the `compare` command used and its result, stated as finite evidence.
