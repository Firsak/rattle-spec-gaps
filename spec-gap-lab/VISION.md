# Vision: security as proof obligations

> Written before `../formal` and `../code`, which have since done part of it. Speculative. The syntax below is invented for illustration and has not been
> checked against the Rattle compiler.

## The idea

In a verified language, security is not a separate layer of checks. It is the same
mechanism as functional correctness: a proof obligation. The only difference is
that it talks about *people* and *two worlds* instead of one result.

Every example here has three levels:

| level | question | today in this repo | in a verified language |
|---|---|---|---|
| 1. Works | is the answer correct? | functional tests, WIT | functional `ensures` |
| 2. Does not leak | does the answer depend only on what the caller may see? | NI, NIm, NIl (sampled) | view theorem + one noninterference lemma |
| 3. The policy is right | does the policy say what we mean? | STP, W1 (sampled) | theorems about the policy, proven once |

Verification moves the risk from the code to the specification. So the goal is
not "proven code". It is short, readable, independently checked security
statements.

## Principles mapped to the language today

| principle | how it maps onto current Rattle features |
|---|---|
| Zero trust | no `requires` on network data, because nobody proves it; only an edge parser with an `ensures` |
| Least privilege | capabilities are values (a tenant-scoped DB handle, a one-document token); policy logic is `#[total]` and pure; IO lives in a thin `#[unconfined]` shell |
| Output control | IO contracts describe system calls, so "this function only writes `encode(respond(view))` to the client socket" is statable |
| Policy as data | rules as an AnTT inductive type; default deny and forbid-overrides-permit proven once |
| Separate channels | logs and caches are outputs with their own observer and their own view |
| Audit | review the printed axioms file (`verdict.axioms`) and the declassification registry, not the whole codebase |

## Why it is heavy today

- Noninterference has to be reduced to the view pattern by hand.
- No effect system yet (an open question in Rattle).
- Database drivers, TLS and system libraries are axioms.
- Contracts are long; the frontend (source → MIR) is trusted.
- Time, memory and side channels are out of the threat model.

## What it could look like

```text
#[policy(Docs)]                       // policy + theorems proven about it
#[observer(principal)]                // compiler derives the NI lemma
#[capabilities(TenantDb, ClientSocket)] // nothing else is callable
fn get_doc(req: Parsed<GetDoc>) -> Response { ... }
```

The build produces a binary **and a security passport**:

```text
theorems   : NI(principal) for 14 handlers, tenant isolation, default deny
axioms     : 3 (db.query filters rows, tls.peer is authenticated, clock is monotone)
declassify : 1 (internal_note -> tenant admins, in view)
not claimed: timing, response size, availability, CDN
```

CI fails on a new axiom or a new declassification unless it is reviewed.
Specification mutants run automatically. A model writes the proofs; a human
reviews only the policy and the theorems, stated in plain language next to the
formal line.

## Scenarios: today → future

| ID | today (this repo) | future |
|---|---|---|
| S01 BOLA | type-bound token, NI tests | `read(&Authorized<R>)` with R fixed by the proof; NI lemma per handler |
| S02 admin shortcut | NI tests | no code path to the store except through `view`; enforced by capabilities |
| S03 extra field | whitelist `VisibleDoc` | field-level labels in the schema; new fields hidden by default |
| S04 mass assignment | strict parse | `Patch<T, principal>` whose writable fields are derived from the policy |
| S05 403 vs 404 | uniform error | errors are values computed from the view, covered by the same NI lemma |
| S06 count leak | count over view | aggregates only through a registered declassification with a "what" bound |
| S07 sort by hidden field | sort keys from view | sort and filter keys typed by visibility label |
| S08 log leak | operator NI test | syscall contract: log fd receives only `encode(operator_view)` |
| S09 cache key | multi-principal NI test | cache as part of server state inside the NI theorem; CDN as a stated assumption |
| S10 TOCTOU | epoch token, Go demo | proof bound to a permission snapshot; distributed part in TLA+ |
| S12 timing | C demo, `Secret<T>` | secret-independence types; constant-time proofs if Rattle adds them |
| S17 deny-all | witness check | non-vacuity theorems required for every policy |
| P1–P4 wrong policy | STP sampling | policy theorems + policy diff analysis (equivalence, implication) on every change |
| B1 forged token | `forbid(unsafe_code)`, runtime registry | no unsafe outside the trusted base; listed in the passport |
| B2 escape hatch | `check_declassify.sh` | declassification as a language construct with what/who/where/when |

## Roadmap for the playbook

1. Write the policy, `view` and the policy theorems first, before any handler.
2. Port the matrix: each sampled spec becomes a theorem, each twin a proof that must fail.
3. Add logs and caches as observers.
4. Publish the passport format and the "Break the spec" challenge.
