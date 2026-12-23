# Plan

A tick means "checked by
running a command".

## Phase 0. Specification without code
- [x] The examples in five languages, run again: Python, Rust, TS, Go
- [x] Their reference was broken: its cache gives an answer after access was revoked. Added `FRESH`, S21, S22
- [x] Twin S23 passed all 11 specs: a PATCH copies a hidden field into a visible one. Added `NIp`
- [x] Model, policy and view in AnTT
- [x] Theorems about the policy (`STP`) and witnesses (`WIT`)
- [x] The matrix as theorems: 216 cells, 203 theorems (`formal/MATRIX.md`)
- [x] Checked again by a second kernel
- [x] Review of the specs by an AI model: it found 7 bad servers (B1–B7) and policy P5, all of which pass the 12 specs
- [x] One contract of five clauses in place of the 12 specs (`formal/src/Contract.antt`)
- [x] Second round of review: no server under the contract is worse than the reference (`formal/src/Only.antt`); the tenant was added to the log
- [ ] Port B1–B7, P5 and the contract to Python
- [ ] A reply and a log line for PATCH, and a link between a write and the epoch

## Phase 0b. Checking the tool itself
The bugs and their sources: `claude_docs/upstream-issues.md`.
- [x] V1. The parser bugs U01–U07 as theorems
- [x] V2. A file leaks through a symlink (U40)
- [x] V3. Two kernels in `formal/check.sh`
- [ ] V4. A witness of an allowed input for each `requires`
- [x] V5. A "break the spec" review from the contracts alone: first pass, findings B1–B7 and P5
- [ ] V6. Mutants of weak contracts (U10–U12); needs the compiler
- [x] V7. U20, U21, U23: `upstream-checks/compiler.sh`. U20 and U23 confirmed; U21 doesn't affect proved code
- [ ] V8. A weekly comparison with upstream

## Phase 1. Code in Rattle
Needs the compiler. Its README gives 4–6 hours for the bootstrap on 12 cores; this machine has 4 cores (8 threads).
- [x] Bazelisk 1.31.0 installed
- [x] Rattle built: 2026-12-23, 01:45–06:33, 4 h 48 min (22.5 h of CPU time). Stages 4 and 5 are equal byte for byte.
      Compiler: `.toolchain/rattle/rattle/build/rattle`, sha256 `f33002fb…5747e0`, log `.toolchain/logs/rattle-bootstrap.log`
- [x] Bazel from the root of the project: `bazel build //code/sift` (the example from the manual). 9 min the first time, with
      the proofs of `core`, `alloc` and `std`; seconds after that
- [x] `view` and `respond` in `.rt`, with the contract `result ≡ answer (view …) request` (`code/server`)
- [x] `save` (PATCH) with a reply, and `log_line`, with contracts
- [x] Theorems about what the contracts mean, and the link from the code to `formal/`
- [x] A demo with a verdict (`code/demo`) and 8 tests with answers written out, not computed
- [x] Planted holes: `tools/plant.py`, 27 of 27 caught as expected (15 in code, 9 in specs, 3 gaps)
- [x] Review of the server's contracts by an AI model, round 1: a leak through time in `save` fixed, theorems made stronger
- [x] Round 2: it found 3 harmful changes, a way round the lint and an empty check in `plant.py`; all fixed
- [x] `code/claims`: promises about the real functions, with no reference to the server's specs
- [x] Round 3: `code/service`, `code/service_claims`, `code/claims`. No hole in the code, but there were ways round the
      promises: five harmful variants built with a verdict. The promises were rewritten to be complete, and the attacks were
      added to `tools/plant.py`
- [x] Round 4: the attacks of round 3 are refused for the right reason. Three more gaps found: the order of a search, new ways
      in that no promise covers, a new field in an answer. Closed with `seen`, an exact order in `Listed`, and a list of ways
      in in `tools/lint.py`
- [x] Round 5: the reviewer approved the code and the promises. Three gaps in the lint (a copy of the sessions, a public
      constant, the tests file) were closed after its report; those changes to the lint haven't been reviewed again
- [x] `tools/plant.py` has 58 holes: proofs refuse 48 (7 of them `weak`), only the lint sees 9, nothing sees 1. All in one run,
      in a clean copy of the repository, with every other check of the project (2026-12-23)
- [ ] Handing out bytes: an answer is written anew at one place, so that a `Vec`'s capacity never gets out
- [x] A store with unique ids: `Store` in `code/service`, an invariant of the type; it gives out the ids itself
- [x] `handle`: one way in, which both answers and writes the log, `save` included
- [ ] The edge: parsing untrusted input with no `requires`
- [x] Only the token names the caller (S16): `handle` has no `User` parameter, and `Sessions` keeps the sessions
- [x] `code/service_claims`: promises about `handle` through the policy, which hold for any sequence of requests
- [ ] Signing in: checking a password, a random token, session expiry. For now `Sessions::open` believes whoever calls it
- [ ] Creating a document through `handle`: ids in sequence give away how many there are, so it needs another kind of id or an
      entry in the S15 registry
- [ ] A limit for the log and for the session table: a stranger can grow the log without end
- [x] Measuring time: `code/timing` and `tools/timing.py`, with all proofs, and with one matching token among random ones too
- [ ] Measuring time as a standing check that can fail (nothing catches `EARLY` by itself)
- [ ] An authorization token that is bound to the id and the epoch (S01–S05, S17)

## Phase 2. Channels
- [ ] The log as an output of its own, with its own observer (S08)
- [ ] Aggregates and a declassification registry (S06, S15)
- [ ] TOCTOU (S10): a model with interleaved steps

## Phase 3. The outside world
- [x] README, guide and languages in pictures and everyday words (`docs/guide.md`, `docs/languages.md`, `docs/img/draw.py`), Apache-2.0 license,
      all in English
- [ ] Review by a human expert
- [ ] FFI to a database, with as few axioms as possible
- [ ] A public challenge, "Break the spec"
- [ ] The text of the research preview
