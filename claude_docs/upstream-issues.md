# Published bugs in Rattle and AnTT, and the plan for checking them

As of 2026-12-23. Rattle: `anthropics/rattle@3237c149` (the only commit; there are no fixes upstream).
Issues and PRs were read through `gh` (395 issues, 306 PRs), and only the technical ones were picked.
A community fork with fixes: `openrattleorg/rattle` (not affiliated with Anthropic, no releases).

**Confidence** (the column that matters most):
- `theorem`: reproduced here and checked by two AnTT kernels;
- `reproduced`: run here;
- `code`: the cause was found in the sources, but the bug wasn't run;
- `report`: only the word of whoever wrote the issue or the article.

There is no official advisory and no CVE. Issue #1691 ("CVE-2026-196767", RCE) has neither a reproduction nor any details, so it isn't
counted as credible.

## 1. The spec is wrong and the proof is right

This is the news that prompted the check: three bugs in the verified parser (Modestas Valauskas, 19 December), and then four
more. The parser is proved equal to the grammar, and the grammar refuses valid programs. That is completeness, not soundness:
these bugs don't make the parser let harmful code through.

| ID | Where | What | Confidence | Source |
|---|---|---|---|---|
| U01 | `syntax/specs/Hints.antt`, `after_bracket` | a hint before `'a'` or `"a"` is refused: `at_stray` is checked before `]` and looks one token too far | theorem | #53 |
| U02 | `Lookahead.antt`, `at_clause` | `trait Shown: spec {}` is refused: `spec {` is taken for the start of a contract | theorem | #53 |
| U03 | `Grammar/Types.antt`, `at_bound` | `-> impl Copy for "x86-64-v3"` is refused: any `for` is taken for another bound | theorem | #53 |
| U04 | `Grammar/Expressions.antt` | a block that ends in `#![allow(..)]` | theorem | #92 |
| U05 | `ItemText.antt` | `ghost x: { ℕ } = { 1 };` in a body is cut off at the first `}` | theorem | #93 |
| U06 | `Hints.antt`, `at_call` | a hint before `crate::m! {}` | theorem | #94 |
| U07 | `Internal/Tests.antt`, `at_item` | `safe fn` in a function's body (and `async extern "C" fn`, which wasn't checked) | theorem for `safe fn` | #95 |

## 2. Weak contracts that pass with a green proof

Independent support for this project's thesis, gathered by people within five days.

| ID | What | Confidence | Source |
|---|---|---|---|
| U10 | zlib: the compression is removed and the program is still proved (`compress` promises only a round trip and "no longer than") | report | #24 |
| U11 | 2 of 3 mutants of a trading module passed `--proved`: the field is in no `ensures` | report | #369 |
| U12 | two mutants of `ratwc` are right on whole input and wrong on input that comes in pieces: no contract links the calls | report | #1662 |
| U13 | 22 gaps in 110 modules, mostly in the branches `None` and `false`, empty input, and "what must not change" | report | #1695 |
| U14 | a `requires` that no input meets: everything is proved, with no warning | report | #1664 |
| U15 | a contract that was written from the code locks in the bug: the proved contract of hyper and h2 refuses the fix | report | #1572 |

## 3. What is proved isn't what is written (front end and compiler)

| ID | What | Confidence | Source |
|---|---|---|---|
| U20 | a library's method silently hides the method of your trait (`Vec::try_push`): rustc prints 1, Rattle 2, with a verdict | reproduced | #335 |
| U21 | `u16::max/min/midpoint/abs_diff` compute without narrowing the operand. The numbers do reproduce, but only in plain Rattle with `proved = False`, where `65536 as u16` breaks its own condition. A proved build refuses such a program, and in the Rust dialect the answer is right with a proof and without. So it isn't counted as a bug in proved code | reproduced, read differently | #281 |
| U22 | dozens of known silent errors from source to MIR | upstream's documentation | `THREAT_MODEL_DETAILS.md` |
| U23 | a name in a `match` that binds catches everything, with no warning (seen in a first build, not from the cache) | reproduced, with a verdict | #1655 |

## 4. The AnTT checker itself

| ID | What | Confidence | Source |
|---|---|---|---|
| U30 | upstream's own record: at least 591 cases of a false "yes" since 31 August; nearly all were found by upstream's own attacks. A false statement was accepted 31 times, and 8 of those cases are open; no user is recorded as having met one | upstream's documentation | `antt/docs/soundness-record.md`, `overview.md` |
| U31 | four LEB128 decoders wrap numbers round (2^64 is read as 0); a fifth checks correctly | code | #1446 |
| U32 | an interface's numbers are cast with `as u32` and no check (2^32 is read as 0) | code | #1452 |
| U33 | `Out::shared` knows a value by its address and doesn't keep it alive; the author found no case of it in the tree | code | #1450 |
| U34 | the Lean translator accepts a theorem that is false in Lean if the project has defined its own `VAdd` | report | #1531 |

U31–U33 are about reading files and the cache. No way to prove something false through them was found, and none is claimed.

## 5. Tools and CI

| ID | What | Confidence | Source |
|---|---|---|---|
| U40 | `antt check` prints the start of the file that a module's symlink leads to: CI secrets leak through a stranger's PR | reproduced | #1517 |
| U41 | `--spec X=foo.txt --output foo.txt` deletes the input before reading it; `{output}.axioms` is always deleted | report | #89, #150 |
| U42 | `x86-run`: an untrusted guest can type into the terminal (`TIOCSTI`) | report | #152 |

## Plan for checking

- [x] **V1. U01–U07 as theorems.** The grammar can be executed, so no compiler is needed. 8 theorems say "refuses", and 9
      controls say "accepts a program that is almost the same". `rustc` 1.90 accepts the programs of U01, U02, U04 and U06; the
      others use syntax of Rattle's own. Code: `upstream-checks/parser-spec`.
- [x] **V2. U40** on a decoy file with a made-up token: `upstream-checks/symlink-leak.sh`. The leak is there.
- [x] **V3. The project's theorems in a second kernel** (`antt-core`, empty cache): `formal/check.sh`. It lowers the risk of U30 but
      doesn't remove it: the second kernel reads files that the first run wrote, and upstream doesn't call it independent either.
- [ ] **V4. U14 as a rule of the project:** each contract with a `requires` comes with a witness of an allowed input.
- [x] **V5. U13 as a step of the review:** the reviewer sees only contracts and definitions, and looks for a wrong
      implementation that meets them. The first pass over the 12 specs gave 8 findings (`formal/src/Survivors.antt`).
- [ ] **V6. U10–U12 as mutants.** Needs the built Rattle compiler.
- [x] **V7. U20, U21, U23** with the built compiler: `upstream-checks/compiler.sh`. U20 and U23 pass with a verdict. U21 doesn't
      affect a proved program. U20 matters most here: it is a way round `authorize()`.
- [ ] **V8. Once a week,** compare new issues and commits upstream with this table.

`upstream-checks/check.sh` repeats V1 and V2 with one command. If it fails after an update of upstream, a bug has been fixed.

## What this changes in the project

1. **Don't run AnTT or Rattle on somebody else's code,** and don't share the cache (U30, U40, U41).
2. **One kernel's verdict isn't enough.** Theorems that get published are checked again by `antt-core` with an empty cache.
3. **Tests of behaviour are required** beside the proof: U20 and U23 pass with a verdict if the contract is silent.
4. **At a security boundary, call methods** through the trait by name, `Trait::method(x)` (U20).

## Sources

- https://modulovalue.com/blog/bugs-in-a-verified-parser/
- https://dlgt.io/blog/anthropic-rattle-verified-language-audit
- https://dev.to/aleksei_aleinikov/anthropic-rattle-explained-what-is-proved-what-is-trusted-and-the-591-checker-errors-in-its-own-53b1
- https://github.com/anthropics/rattle/issues (the numbers in the tables)
