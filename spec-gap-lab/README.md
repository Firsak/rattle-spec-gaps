# spec-gap-lab

> **Research preview. Toy code. Not a security library, not audited, not for production.**
> Nothing here is formally proven: the "specifications" are executable checks
> (contracts, types, two-run tests) standing in for what a verified language such
> as [Rattle](https://github.com/anthropics/rattle) would prove.

**Question:** in a language where `requires`/`ensures` are *proven*, how can a
server still leak data?

**Short answer:** through the specification. A proof shows that the code matches
the spec. If the spec is too weak, about the wrong thing, about the wrong channel,
or encodes the wrong policy, the proof is green and the data still leaks.

This folder is a catalogue of such gaps. Each gap has a vulnerable twin, a weak spec
that misses it, a stronger spec that catches it, and the bypasses of naive fixes.

## The central idea: one view theorem instead of many checks

"The user only gets what they are entitled to" is a statement about **two runs**
(noninterference): two databases that look the same to Bob must produce the same
answer for Bob. A single-run `ensures` cannot say that.

The workaround used by Blockaid, UrFlow and LWeb is to route every answer through a
projection:

```text
// illustrative, not checked against the Rattle compiler
fn handle(req: Parsed<Request>, who: &Principal) -> Response
    ensures { result == respond(req, view(POLICY, who, db.now)) }   // respond() cannot see db
```

If that holds, noninterference follows from one lemma, and the only place where a
policy mistake can hide is `view`. So `view` and the policy get their own tests
and theorems.

See [the pictures](../docs/languages.md) for how each language protects, [DIAGRAMS.md](DIAGRAMS.md) for illustrated explanations of every principle, and [VISION.md](VISION.md) for how this could look in a verified language in the future.

## Quick start

```bash
./run_all.sh          # runs everything, writes RESULTS.md (about 20 s)
```

Requirements: python3 ≥ 3.10, node ≥ 22.18 (tsc optional), rust/cargo, go ≥ 1.22,
cc. No third-party packages.

| dir | language | what it shows |
|---|---|---|
| `python/` | Python | policy-as-data, `view`, 17 vulnerable twins, 12 specs, **mutation matrix**, exploits, naive-fix bypasses |
| `rust/` | Rust | the same patterns enforced by types; `compile_fail` tests for what the compiler blocks, plus a working `unsafe` forgery and a weak API |
| `ts/` | TypeScript | types are erased: `as any` forges a branded token under `--strict`; runtime capability as the counter; `__proto__` bypass of a blacklist |
| `go/` | Go | TOCTOU after revocation ("new enemy"): almost every one of 3000 staged races leaks; 0 with an epoch-bound token |
| `c/` | C | two comparisons with the same functional contract; timing recovers the secret from one of them |

## What the mutation matrix says

Run `python3 python/matrix.py`. Rows are implementations, columns are specs.
`X` means the spec found a counterexample.

| spec | kind | written against |
|---|---|---|
| W1 same tenant | single run | independent of the policy |
| W2 ids in view, W3 fields = view | single run | the system's own policy |
| NIw | two runs, weak generator (varies only hidden titles) | the system's own policy |
| NI, NIm, NIl | two runs: response / after other users' requests / operator's log | the system's own policy |
| FRESH | a history of reads, writes and revocations: the answer must be the one an empty cache would give | the system's own policy |
| MA | write whitelist | independent |
| NIp | two runs: after the same PATCH, worlds that looked the same to a reader still do | the system's own policy |
| WIT | witness: some request must succeed | independent |
| STP | theorems about the policy itself | independent of the code |

Findings (see `RESULTS.md` for the full table):

1. **No single spec catches everything.** Every twin is killed by some spec, and
   none by all of them.
2. **Noninterference cannot see policy bugs.** P1–P4 (wrong policy, reference
   code) pass every NI spec, because NI is relative to the policy. Only theorems
   about the policy (STP) or an independent spec catch them.
3. **A dumb independent spec beats a smart dependent one.** W1 ("same tenant")
   catches the deleted cross-tenant rule (P1); every NI check misses it.
4. **The checker is a spec too.** NIw is a real noninterference test with a lazy
   generator, and it misses S03, S05, S07, S08 and S09.
5. **Secure because useless.** Deny-all (S17, P3) passes every safety spec. Only a
   witness or a non-vacuity theorem catches it.
6. **The reference was wrong too.** The first version of these examples cached answers under `(principal, request)`, and
   its reference passed all ten specs. After a share was revoked, the old answer was still served. No spec had a
   history with writes. `FRESH` has one, and the old reference is now twin S21.
7. **A write whitelist says which field, not what value.** S23 saves the internal note into the title. MA is content,
   since a title may change, and all eleven specs of the time passed it. `NIp` is noninterference for writes.
8. **Channels are separate.** The response can be perfect while the log (S08) or a
   shared cache (S09) leaks. Each output needs its own reader and its own view.

## Scenario catalogue

| ID | gap | demo | misses it | catches it | naive fix → bypass | counter |
|---|---|---|---|---|---|---|
| S01 | BOLA: checks tenant, not owner | py, rust `read_weak` | W1 | W2, NI | token checked but not bound to the id | id taken from inside the proof (`Db::read`) |
| S02 | admin shortcut skips tenant | py | NIl, MA | W1, NI | — | no fast paths around `view` |
| S03 | blacklist projection | py, ts | W1, W2, NIw | W3, NI | add the field to the blacklist → next new column leaks | whitelist `VisibleDoc` / DTO |
| S04 | mass assignment | py, ts | all read specs | MA | blacklist `isAdmin` → `__proto__` | strict parse into known fields |
| S05 | 403 vs 404 | py | single-run specs, NIw | NI (existence varied) | uniform 404 → timing difference | errors built from the view; time is out of model |
| S06 | count over hidden rows | py | W1–W3 | NIw, NI | add ±1 noise → averaging | count over the view; real DP with a budget |
| S07 | sort by hidden field | py | W1–W3, NIw | NI | — | sort keys come from the view |
| S08 | content in logs | py | every response spec | NIl | redact one key → another one leaks | the log is a second output with an operator view |
| S09 | cache key without principal | py | single-request specs | NIm | key includes user → CDN ignores it | key from principal + `Cache-Control: private` (CDN is out of model) |
| S21 | cache survives writes and revocation | py | all ten original specs | FRESH | drop the entry on PATCH → unshare and demotion are missed | an epoch in the key, moved by each write and each change of rights |
| S22 | cache key has the user id, not the role | py | all but FRESH | FRESH | — | the whole principal in the key |
| S23 | PATCH copies a hidden field into a visible one | py | all but NIp | NIp | — | new values come from the request or from the writer's view, never from the row |
| S10 | TOCTOU after revoke | go, rust | any single-step spec | epoch-bound token | re-check later → still racy | check and read in one critical section; across machines: TLA+ |
| S12 | timing on token compare | c | every functional spec | nothing functional | `ct_eq` → length still leaks; compiler may re-add branches | `Secret<T>` without `==`, vetted constant-time lib, asm review |
| S17 | deny-all | py | all safety specs | WIT | — | witnesses / non-vacuity theorems |
| P1–P4 | wrong policy | py | all NI specs | STP, W1 | — | independent policy theorems, policy diff analysis |
| B1 | forged proof token | rust `unsafe`, ts `as any` | the type checker | `forbid(unsafe_code)`, runtime registry | — | ban unsafe in app crates; runtime capability |
| B2 | declassification escape hatch | rust `expose_secret` | the types | `check_declassify.sh` | — | registry: what / who / where / when |

## Proven / trusted / assumed / not claimed

- **Proven:** nothing in this folder. The checks sample random worlds (400 trials per spec, fixed seeds). The same
  matrix is stated as AnTT theorems in `../formal`.
- **Trusted:** the specs themselves, the generators, the toolchains.
- **Assumed:** single process, in-memory store, honest operating system.
- **Not claimed:** timing beyond the C demo, response sizes, availability (DoS),
  persistence, distributed caches and replicas.

## How this maps to Rattle

| here | in a verified language |
|---|---|
| `view(policy, p, db)` + `respond(req, view)` | `ensures result == respond(req, view(...))` and one noninterference lemma |
| `Untrusted<T>` → `parse_*` | edge types; no `requires` on network data (nobody proves it) |
| `Authorized` token bound to id + epoch | proof-carrying authorization, a witness bound to a snapshot |
| STP policy theorems | theorems about the policy, proven once |
| vulnerable twins + matrix | mutation testing of specifications (IronSpec, MutDafny) |
| `check_declassify.sh` | reviewing the axioms file (`verdict.axioms`) and the declassification registry |

Rattle's own threat model excludes time, memory and side channels, and treats
foreign-function contracts as axioms. S10, S12 and database/TLS bindings stay
outside the proof there too.

## Break the spec

The challenge for contributors: write a vulnerable twin that leaks data and passes
**every** spec in the matrix. Every such twin is a finding.

It has been answered. A review by an AI model found seven servers and a policy that pass all twelve specs. They are proved in
`../formal/src/Survivors.antt`, and are not ported to Python yet. One contract refuses them all, and gives the twelve
specs as consequences: `../formal/src/Contract.antt`.

## References

- Rattle: [README](https://github.com/anthropics/rattle), [threat model](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md)
- Clarkson & Schneider, [Hyperproperties](https://www.cs.cornell.edu/fbs/publications/Hyperproperties.JCS.pdf)
- Blockaid, [OSDI 2022](https://www.usenix.org/conference/osdi22/presentation/zhang); UrFlow, [OSDI 2010](https://adam.chlipala.net/papers/UrFlowOSDI10/UrFlowOSDI10.pdf); LWeb, [POPL 2019](https://arxiv.org/abs/1901.07665); STORM, [OSDI 2021](https://www.usenix.org/system/files/osdi21-lehmann.pdf)
- IronSpec, [OSDI 2024](https://www.usenix.org/conference/osdi24/presentation/goldweber); Fonseca et al., [EuroSys 2017](https://www.semanticscholar.org/paper/An-Empirical-Study-on-the-Correctness-of-Formally-Fonseca-Zhang/2817df10c4ffe29482928cb97b8ee89d8560b4cd)
- Cedar: [Lean model](https://github.com/cedar-policy/cedar-spec/blob/main/cedar-lean/README.md), [How we built Cedar](https://cdn.amazon.science/d3/86/99db1aa142ffb6981d86dc849e4c/how-we-built-cedar-a-verification-guided-approach.pdf)
- Sabelfeld & Sands, [Declassification: dimensions and principles](https://www.cse.chalmers.se/~andrei/sabelfeld-sands-jcs07.pdf)
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/); [LINDDUN](https://linddun.org/linddun-go-categories/)
- seL4, [What the proofs assume](https://sel4.systems/Verification/assumptions.html)

License: Apache-2.0, see `../LICENSE`.
