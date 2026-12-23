# Architecture

## The question

The code is proved, and the data leaks. Where is the mistake? In the specification, in the policy, in a channel that the
specification didn't mention, or in the tool. The project collects such holes and shows for each one which contract lets it
through and which one catches it.

## Parts

| Folder | What is in it | What checks it |
|---|---|---|
| `spec-gap-lab/` | small examples in Python, Rust, TS, Go, C | random worlds, 400 trials per spec |
| `formal/` | the same matrix as AnTT theorems | AnTT's kernel, then the second kernel `antt-core` |
| `code/server/` | the server in Rattle: `respond`, `save`, `log_line`, with contracts | `rattle`: the crate's theorem; `tools/plant.py`: planted holes |
| `code/claims/` | promises about the server from outside: contracts through the policy, with no reference to `code/server/specs` | the crate's theorem |
| `code/service/` | the only way in: a token, a store with unique ids, a log | as for `server` |
| `code/service_claims/` | promises about the service from outside, through the policy | the crate's theorem |
| `code/demo/` | a program that calls all four crates | the verdict on the whole executable |
| `code/sift/` | an example from Rattle's manual, which checks the setup | `bazel build` |
| `upstream-checks/` | reproductions of published bugs in Rattle | `upstream-checks/check.sh` |
| `tools/matrix.py` | prints the proved matrix and compares it with Python's | — |
| `.toolchain/` | the clone of Rattle, the built AnTT and compiler, logs; not part of the project | — |

## The modules of `formal/src`

A reviewer only has to read `Contract`, `Model`, `Policy`, `View`, `Docs`, `FRESH` and `STP` from `Specs`, and five functions
from `Server`. The machine checks the rest.

| Module | Role |
|---|---|
| `Model` | people, documents, metadata |
| `Policy` | the policy language: deny by default, `forbid` beats `permit`, the order of rules doesn't matter |
| `View` | what a person may see, by a whitelist of fields |
| `Server` | a server of four parts: answer, log line, cache key, PATCH |
| `Specs` | 12 specs, without proofs |
| `Docs` | the policy of the document service |
| `Twins` | 13 vulnerable servers and 4 wrong policies |
| `Laws` | general lemmas |
| `DocsPolicy` | theorems about the policy |
| `Worlds` | people and documents for counterexamples |
| `Matrix` | one theorem per cell |
| `Survivors` | 7 servers (B1–B7) and policy P5, which pass all 12 specs and are bad all the same (found in a review by an AI model) |
| `Contract` | one contract of five clauses in place of the 12 specs, and `Meant` for the policy |
| `ContractProofs` | the reference meets it, the server's 11 specs follow from it (`STP` is part of `Meant`), and all 25 bad cases break them (S: 13, B: 7, P: 5) |
| `Only` | the contract determines the server uniquely, but for the cache key, and `Meant` determines the policy's decisions uniquely |

## The main idea

`answer : List Visible → Req → Resp` doesn't take the database. So noninterference for any policy is proved in one line, and
the only places left for a mistake are `view` and the policy. There is a price: since the theorem holds for any policy, it says
nothing about whether the policy itself is right. The separate `STP` theorems are for that.

## Why a contract and not a list of specs

Each of the 12 specs catches its own class of mistakes, and in one pass the reviewer found seven servers in the gaps between
them. A contract doesn't say what must not happen. It says what the answer equals: `respond ≡ answer (view …)`. That leaves
fewer gaps, but it can't see a mistake inside `answer`, `view` or `edit_text` themselves, so a person has to read those. The
module `Only` proves that a server under the contract differs from the reference only in its cache key. So a mistake can only be
in those definitions or in what the model assumes, such as the epoch.

## What is simplified

- A text is an opaque number. A search is equality, not a substring.
- The cache is a relation: a server may return a fresh answer, or any earlier one with the same key. This covers eviction.
- A PATCH can't change `shared`. Revoking access is modeled by a change of the database between epochs.
- A PATCH has neither a reply nor a log line. The 403/404 oracle on writes, and edits that aren't logged, can't be expressed.
- That a write moves the epoch is assumed and not proved: `patch` and epochs aren't linked in the model.
- Time, the size of an answer, concurrency and the network are outside the model.
- The Rattle code is linked to the model in part; see the next section.

## The server in Rattle

`code/server/specs/Lib.antt` is the contract. It imports the policy (`Policy`, `Docs`) straight from `formal/`, so there is no
second copy: `code/BUILD.bazel` makes `formal/` a logic library. `view` and `answer` are written anew, because in the code a
text is bytes and not a number.

| Function | Contract |
|---|---|
| `respond` | `result ≡ answer (view caller db) request` |
| `save` | `db.new ≡ saved …`, and the reply is `result ≡ outcome … (view caller db.old)` |
| `log_line` | `result ≡ line caller request response` |

The whole crate is `#![total]`: it doesn't panic and it always ends (Rattle doesn't rule out running out of stack or memory).

`specs/Lemmas/Meaning.antt` says what follows from the contracts: equal views give equal answers, another tenant can't be seen,
only admins see notes, `save` shows others nothing beyond their `view` and the text of the request and says honestly whether it
saved, sorting loses nothing, and the words of a search don't get into the log.
`specs/Lemmas/Model.antt` links the code to `formal/`: `view`, the answer to a GET, the documents found and how many, PATCH, and
the log line are the model's.

The types make some of the holes impossible to write: `Change` has no owner and no tenant (S04), `Resp` has no "forbidden"
(S05), and `Line` has no field for text (S08; but `One(u32)` could carry somebody else's number, so there is a theorem about the
log line). There is no cache, so S09, S21 and S22 don't apply to this server.

Not linked to the model: the order of search results, and the reply of `save`, which the model doesn't have. `Meaning` has
theorems about both.

### What `code/claims` is for
The theorems in `specs/Lemmas` are about the server's definitions. If the contract of `respond` is pointed at another
definition, they stay true and notice nothing (`SPEC_BYPASS`). `claims` calls the real functions and makes its promises in its
own words: `ask_twice` (two databases in which a person sees the same give one answer), `get`, `save_twice`, `search`,
`log_two_searches`. Not all of them are complete: `save_twice` doesn't say whether the reply is right. `service_claims`
promises that.

## The service: the only way in

`code/server` is a pure core. It believes any `User`, and it doesn't ask that ids be unique: if one is repeated, `save` changes
all of the caller's own documents with that id, and a GET shows the first. `code/service` puts a door in front of the core:
`handle(sessions, store, log, token, request)`. `handle` isn't given the caller's name, only a token.

| Type | What a contract sees | What it promises |
|---|---|---|
| `Sessions` | a function from a token to `Unknown`, `Closed` or `Open(user)` | a token that is taken or closed isn't given out again; `close` touches one session |
| `Store` | the list of documents and the next id | it gives out the ids itself, they are unique (an invariant of the type), and after 2^32 − 2 it refuses |
| `Log` | the list of lines | only `handle` adds lines, exactly one per request, also for `save` and for strangers |

The fields of all three types are private. `sessions` is passed as `&`, so a request can't open a session: the type itself
promises that. A closed session is marked and not removed, or else its token could be given to somebody else.

`code/service/specs/Lib.antt` is the contract, and `specs/Lemmas/Meaning.antt` is what it means. A reviewer should start with
`code/service_claims`, which promises the same about the real functions, through the policy and the types, with no reference to
the service's specs. There is a promise for each public function, and it is meant to be complete: what the function returns and
what it changes. The promises know nothing of a new way in (a function, constant, trait, `impl` or second file).
`tools/lint.py` looks for those, by the kinds that are known, and it sees only that a call is there, not how much is promised:

| Promise | About |
|---|---|
| `start` | At the start nobody is signed in, there are no documents, and the log is empty |
| `ask` | `Right`: from whose token it is and what was asked, it says what the reply has to be and what became of the documents. Also: no ids are used up, and one line goes into the log (who, what they asked without any text, the status of the reply they got) |
| `ask_twice` | Databases in which the token's owner sees the same give one reply and one log line, however much is hidden and whoever else is signed in. `still`: whatever request comes, databases that a person can't tell apart stay that way, so the guarantee holds for any sequence of requests |
| `sign_in`, `sign_out` | A new token opens a session; one that is taken or closed doesn't change; nobody else's session is touched. A closed token is closed for good |
| `add` | The document is stored as it was given, under the next number, which nobody had |
| `lines` | The operator sees the whole log |

`seen` in `code/claims/specs/Lib.antt` is everything that a person sees. It lists the fields, so a new field breaks it. The
order of a search is fixed exactly. While it was left open, the reviewer built a service whose order gave away whether the
store had over a hundred documents.

### What is taken on trust
- Whoever calls `Sessions::open` has checked the person and picked a random token. There is no password, expiry or generator here.
- Whoever calls `Store::add` may create any document. That can't be done through `handle`, on purpose: a number in sequence
  would tell a stranger how many documents there are.
- There is one copy of the sessions, of the documents and of the log: these types have no `Clone`, or else a copy of the
  sessions would outlive a sign-out. Only the lint watches this.
- The program keeps one `Sessions`, one `Store` and one `Log`. Nothing stops it from putting an empty one in place of any of
  them, the log included: no function removes lines, but `*log = Log::new()` builds with a verdict.
- The core `server` can still be used by crates in `//code`. A program that calls it directly goes round the door.

### What the proof doesn't say
- **Time.** `EARLY` in `tools/plant.py`: a token comparison that stops early passes every proof and test. `tools/timing.py`
  builds both versions with all proofs, at the default level of optimization, and measures 2000 refusals against 2000
  sessions. If all tokens begin like the guess, the early stop takes 7.7 ms with no byte right and 88 ms with 30 of 32 right,
  about 11 times as long. With one such token among random ones, the gap is about 1 %. The service reads all 32 bytes: 88 ms
  for both guesses. These are medians from one laptop (i7-8665U), on 2026-12-23. No real attack was tried.
- **Memory.** The heap or the stack may run out. The log grows with each request, also a stranger's.
- **What a clause can't see.** Two `Vec`s with different capacities are equal to it, and the contract is silent about statics. A
  proved server can carry out somebody's secret that way: `CAPACITY`, `CLEARED` and `STATIC` in `tools/plant.py`.
  `tools/lint.py` looks for the words that this usually comes with, and there are ways round it. Only handing out bytes that
  were written anew can close the channel.

### Four kinds of planted holes
`CODE`: the code is wrong, and the proof and a test refuse it. `SPEC`: the code and the spec are wrong in the same way, and
theorems from `specs/Lemmas` or the promises refuse it. If the tests pass all the same, the hole is marked `weak` and counted
apart: perhaps only a proof stopped fitting. `GAP`: the proofs (with the demo) and the tests pass, and the lint names the word.
`BLIND`: nobody notices, and such a hole isn't counted as caught. Each crate has a copy without holes, on which everything has
to pass and the lint has to be silent.
