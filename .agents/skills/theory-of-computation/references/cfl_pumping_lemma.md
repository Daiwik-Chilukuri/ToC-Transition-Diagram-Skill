# Pumping lemma for context-free languages and non-context-free languages

Contents: 1 The lemma · 2 Why it holds · 3 Proof template · 4 Worked examples · 5 Closure arguments · 6 Exercise 1.6.5 guide · 7 Checking a witness

## 1. The lemma (Theorem 1.6.3)

If $L$ is context-free, then there is $k\ge1$ such that every $\omega\in L$ with $|\omega|\ge k$ can be written $\omega=uvxyz$ with

1. $vy\ne\varepsilon$,
2. $|vxy|\le k$,
3. $uv^ixy^iz\in L$ for every $i\ge0$.

It is a necessary condition. Use it only to prove a language **not** context-free; it never proves context-freeness.

## 2. Why it holds (§1.6)

- The **fanout** $\phi(G)$ is the longest right-hand side. A parse tree of height $h$ has a yield of length at most $\phi(G)^h$ (Lemma 1.6.1, by induction on $h$).
- So a yield longer than $\phi(G)^h$ forces a path longer than $h$ (Corollary 1.6.2).
- With $k=\phi(G)^{|\mathcal V|+1}$, take a smallest parse tree of $\omega$. Some path has at least $|\mathcal V|+2$ nodes, so by pigeonhole a variable $A$ repeats on it. Then $S\Rightarrow^*uAz$, $A\Rightarrow^*vAy$, $A\Rightarrow^*x$, so the part between the two $A$'s can be repeated or removed.
- $vy\ne\varepsilon$ because the tree is the smallest one. $|vxy|\le k$ because $A$ is chosen as low as possible, so its subtree has height at most $|\mathcal V|+1$.
- The notes ask (p. 26) whether $k=\phi(G)^{|\mathcal V|}+1$ also works. The repetition step does: $|\omega|>\phi(G)^{|\mathcal V|}$ still forces a path with a repeated variable. But the bound $|vxy|\le k$ does not follow. The upper subtree has height at most $|\mathcal V|+1$, which only gives $|vxy|\le\phi(G)^{|\mathcal V|+1}$, and that can exceed $\phi(G)^{|\mathcal V|}+1$. So the proof as written needs $k=\phi(G)^{|\mathcal V|+1}$.

## 3. Proof template (the adversary game)

1. Assume $L$ is context-free and let $k$ be its pumping length. $k$ is **arbitrary**: you don't choose it.
2. **You** choose $\omega\in L$ with $|\omega|\ge k$, built from $k$ (e.g. $a^kb^kc^k$).
3. The adversary chooses **any** split $uvxyz$ with $vy\ne\varepsilon$ and $|vxy|\le k$. You must handle every split, usually by cases on which blocks $v$ and $y$ touch. $|vxy|\le k$ means $vxy$ can touch at most two adjacent blocks when each block has length $k$.
4. **You** choose $i$ (usually $0$ or $2$) so that $uv^ixy^iz\notin L$ in every case.
5. Conclude that $L$ is not context-free.

Common mistakes: fixing $k$ to a number; choosing the split yourself; forgetting the case where $v$ or $y$ straddles two blocks (pumping it then breaks the order, e.g. $ab$ inside $v$ gives $\ldots abab\ldots$); dropping $vy\ne\varepsilon$; testing only one $i$ when a case needs another.

## 4. Worked examples (Examples 1.6.1–1.6.3)

- **$a^nb^nc^n$:** take $\omega=a^kb^kc^k$.
  - If $v$ or $y$ contains two kinds of symbol, then $uv^2xy^2z$ is out of order.
  - Otherwise $v$ and $y$ each lie inside a single block. Since $|vxy|\le k$, they touch at most two of the three blocks, so pumping changes at most two counts and leaves the third behind.
- **$\{1^{m^2}\}$:** take $\omega=1^{k^2}$. Then $k^2<|uv^2xy^2z|\le k^2+k<(k+1)^2$, so the length is not a square.
- **Equal numbers of $a$, $b$ and $c$** (by closure): intersect with the regular $a^*b^*c^*$ to get $a^nb^nc^n$. If $L$ were a CFL, this intersection would be one too (Theorem 1.5.1), but it isn't.

## 5. Closure arguments (Example 1.6.4, Remark 1.6.6)

- **Intersection fails:** $\{a^mb^mc^n\}\cap\{a^mb^nc^n\}=\{a^nb^nc^n\}$. Both inputs are CFLs; the result is not.
- **Complement fails:** if CFLs were closed under complement, they would be closed under intersection too, by De Morgan: $L_1\cap L_2=\overline{\overline{L_1}\cup\overline{L_2}}$.
- **Reduction to a known non-CFL:** intersect with a regular language, or apply a CFL-preserving operation (union, concatenation, star, reversal), to reach a known non-CFL. This is often shorter than pumping.
- **Unary alphabets:** every CFL over a one-symbol alphabet is regular (Remark 1.6.6). So $\{1^p : p \text{ prime}\}$ and $\{1^{m^2}\}$ are non-CFL because they are non-regular, but you still need a CFL pumping or closure argument to show it.

## 6. Exercise 1.6.5 guide (pick the witness, then the case split)

| # | Language | Witness $\omega$ | Key cases |
|---|---|---|---|
| 1–3 | $1^{m^2}$, $1^{m^3}$, $1^{m^4}$ | $1^{k^2}$, $1^{k^3}$, $1^{k^4}$ | with $i=2$ the length lands strictly between two consecutive powers (the gap exceeds $k$) |
| 4 | $1^p$, $p$ prime | $1^p$, any prime $p\ge k$ | $i=p+1$ gives length $p(1+|vy|)$, which is composite |
| 5 | $a^nb^nc^n$ | $a^kb^kc^k$ | §4 |
| 6 | $a^mb^mc^nd^m$ | $a^kb^kd^k$ (take $n=0$) | $vxy$ touches at most two adjacent blocks, so one of the $a$/$b$/$d$ counts is left behind. Don't include $c$'s: pumping only $c$'s stays in $L$ |
| 7 | the same with $n\ge1$ | $a^kb^kcd^k$ | as #6; a split that pumps only the single $c$ fails at $i=0$ (that would need $n=0$) |
| 8 | $a^mb^nc^md^m$ | $a^kc^kd^k$ (take $n=0$) | as #6, with the $b$'s free |
| 9 | $a^{2^m}$ | $a^{2^k}$ | $2^k<|uv^2xy^2z|\le2^k+k<2^{k+1}$ |
| 10 | $\omega\omega$ | $a^kb^ka^kb^k$ | where $vxy$ sits relative to the midpoint. $a^kba^kb$ is a **bad** witness (one split survives) |
| 11 | $\omega\omega\omega$ | $(a^kb^k)^3$ | as #10, three copies |
| 12 | $\omega\tilde\omega$ | $\omega=a^kb^ka^k$: $a^kb^ka^kb^ka^kb^k$ | as #10. $a^kb^kb^ka^k$ is a **bad** witness: every $a^jb^{j+m}a^m$ is in $L$, so pumping across the $a\mid b$ boundary stays in $L$. $(ab)^k(ba)^k$ fails for $k\ge4$ |
| 13 | equal numbers of $a$, $b$, $c$ | closure with $a^*b^*c^*$ | §4 |

Every witness above was checked with `toc.py pump --cfl` for several values of $k$. The "bad witness" notes come from that check. The written case analysis must still cover an arbitrary $k$.


## 7. Checking a witness with the tool

```bash
python <skill>/scripts/toc.py pump --cfl --predicate "<membership in w>" --word aaaabbbbcccc --k 4
python <skill>/scripts/toc.py pump --predicate "<membership in w>" --word aaabbb --k 3        # regular lemma (xyz)
```

`pump` tries every legal split for one concrete $k$ and reports any split that survives pumping with $i\in\{0,2\}$ (change this with `--i 0,2,3`). If any split survives, your witness or your choice of $i$ is wrong; for example `abab` is a bad witness for #a = #b. If none survives, that is a sanity check for that one $k$; the written proof must still handle an arbitrary $k$.
