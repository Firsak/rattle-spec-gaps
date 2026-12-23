# Findings and traps

## About specifications
1. **A reference can have holes too.** A cache under the key `(person, request)` passed all 10 original specs and gave an
   answer after access was revoked. No spec had a write in its history. `FRESH` fixes that.
2. **A whitelist of fields doesn't say where a value came from.** S23 puts a hidden note into the title. `MA` is content:
   only the title changed. `NIp`, noninterference for writes, fixes that.
3. **Noninterference doesn't see mistakes in the policy.** This is now a theorem, `reference_NI`: it holds for any policy.
4. **Sampling is weaker than proof.** S22 × NIm: the Python generator never builds the history that is needed, and in AnTT
   the counterexample is written out. `FRESH` missed S22 at first, until the generator was aimed at it.
5. **A proof doesn't save you from a wrong spec.** The bugs in Rattle's parser (U01–U07) are of the same kind as S23.
6. **Twelve specs are worse than one contract.** A review by an AI model found seven servers and a policy that pass all 12:
   - B1: the note gets into `body` through a PATCH, and those with a share read it. `NIp` takes the request's text to be public.
   - B2: a write to another tenant, if people's numbers are the same in both. `MA` checks the owner and not the tenant.
   - B3: a PATCH erases the fields that it doesn't name.
   - B4: a request for document 12 gets document 11 with status 200.
   - B5: the server does almost nothing. B6: the log blames somebody else.
   - B7: the text of a search in the log. That was a mistake in the model; the Python version doesn't write it.
   - P5: a policy in which sharing gives nothing.
   The contract `respond ≡ answer (view …)`, with clauses on the cache, writes and the log, refuses them all.
7. **If a contract determines the behaviour, look for mistakes in the definitions.** The second round of review proved
   uniqueness and found a mistake in the reference itself: the log wrote a person's number without the tenant. What remains
   is the assumption that each write moves the epoch: `not_a_history` shows that `FRESH` says nothing without it.
8. **A contract on a value doesn't see channels outside the value.** The reviewer carried out a letter of a hidden note
   through a `Vec`'s capacity and through a static, with a full verdict. The contracts here don't rule that
   out, since they say nothing of these channels. That leaves the lint.
9. **The order of `&&` is a channel.** `doc.id == target && can_read(…)` spent time on checking the rights only if the
   document existed: 16.6 ms against 0, with the same reply. The rights are checked first.
10. **The spec has to be broken too.** While `plant.py` broke only the code, it tested the prover and not the spec. Breaking
    the code and `specs/` in the same way passed with a verdict. Now the theorems about meaning catch that.
11. **A refused proof isn't a refutation.** A tactic may just have failed. So each hole is also run: `result ≡ …` leaves one
    value, and any other answer does break the contract.
12. **A theorem about a definition doesn't protect a contract that no longer refers to it.** So `code/claims` promises the
    same about the functions themselves, in its own words.
13. **A check needs a control that can fail.** `plant.py` wrote "the lint objects", and the lint objected to every copy,
    because of lines that `plant.py` itself had added. The conclusion turned out to be right, but it hadn't been shown.
14. **Stopping early when comparing a token passes the full verdict.** The contract is about the value, and the time differs
    about 11 times, in a test where every session's token began like the guess, and by about 1 % with random tokens
    (`tools/timing.py`). It is a ready example for "Break the spec": the proof, the tests and the lint are silent, and only
    measuring shows it. A number without the program that gave it is worth nothing: the first one couldn't be repeated.
    A small gap needs a fair pair of guesses too: at first more random tokens began like one guess than like the other, and
    that alone was half of the gap.
15. **A promise with an "if" has to be checked for being empty.** `sign_in` said "if it returned `true`, the session is
    open", and a service that lets nobody in met that. Each prohibition needs a clause saying that what is allowed does
    happen.
16. **An id in sequence is a channel.** Unique ids are easy to make, but the number tells a stranger how many documents there
    are.
17. **A typo is no check.** A false theorem in a copy was refused at first because of a wrong name. Read why something was
    refused.
18. **A hole goes where nothing is said.** Each promise about the service was true, but they were silent about the
    constructors, what a search does, the next id and reading the log. The reviewer built, with a verdict, a service whose
    search erased the documents of every company. The cure isn't one more property but completeness: one promise per
    function, which determines all that it returns and changes.
19. **"The same for two databases" also holds for empty databases.** Noninterference doesn't forbid erasing everything. It
    needs a companion that says what does happen to the data.
20. **A refusal because of a name is no refusal.** Once one name in a proof was adjusted, the "caught" hole passed.
    `plant.py` has to fit the proofs to the hole itself, as the attack's author would.
21. **What is left open is a channel.** "The order isn't fixed, but it gives nothing hidden away" turned out to be false:
    databases were compared position by position, and so only those of one length. Compare what a person sees (`seen`), and
    fix the order.
22. **Promises are about the functions that they call.** A new trait or a second file opens the data past every promise, and
    the verdict accepts it. The language can't say "there are no other ways in", so what remains is the list in the lint.

## About Rattle
- A type's model can be a function (`Sessions` is "token → what it opens"). Then the contract doesn't tell how the table is
  built.
- Other crates don't see the invariant of a type with private fields. It has to be repeated in an `ensures`, like `unique` on
  `handle`.
- `lemmas/` is `specs/Lemmas/` under another name. Another crate can't use proofs from `proofs/`.
- A helper in a `where` needs its full type: a `_` in its signature isn't inferred.
- The compiler takes 4 h 48 min to build on 4 cores; `core`, `alloc` and `std` take 9 min to prove; after that a crate takes
  seconds.
- `rattle_logic` gives a crate an AnTT library of your own. The same `logic` has to be named on `rattle_test` and on the
  program.
- The names of facts in goals come from the conditions in the code (`if-can_read`). Swap the sides of an `&&`, and a proof by
  hand no longer fits.
- `*.dev` skips the tests. Only the full build refused `count as u32` in a test.
- After an edit of `.bazelignore` the first build didn't find the files, and the second one passed.

## About AnTT
- A helper in a `where` doesn't see the function that it stands under. Pass it the recursive call as an argument.
- The fields of a record are closed to other modules until they are marked `pub`.
- Take `length` from `native.List`: the one in `std.List` has another type of numbers.
- Definitions of others are closed. To compute with Rattle's grammar, a list of 126 names is needed
  (`parser-spec/unfold.py`).
- `file` in Rattle's grammar doesn't parse the bodies of functions; `body` does. The first version of theorem U01 was wrong
  for that very reason, and the checker refused it.
- Check the checker: 5 cells that were spoiled on purpose were refused.
- Building AnTT on 4 cores (8 threads) took 25 minutes; checking the whole project takes about 2 seconds.
