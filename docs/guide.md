# The guide

The [front page](../README.md) tells the story of Bob and the secret note. Here is how the server keeps that note from him, how
this can still go wrong, and how mistakes were looked for.

## 1. Who sees what

Ann shared her plan with Bob. Dee is an admin of their company. Cid works there too, but nobody shared the plan with him. Eve is
an admin of another company that uses the same server.

![What each of six people gets of one document](img/access.svg)

Cid is told "no such document" and not "you may not see it". Otherwise he would know that there is one.

<details>
<summary><b>In technical words</b></summary>

These are the rules on who may read, from [`formal/src/Docs.antt`](../formal/src/Docs.antt):

```text
permit owns basic          owners read their documents
permit is_shared basic     so do those they share with
permit is_admin full       admins read everything, with the notes
forbid other_tenant        but nobody reads another company's documents
```

A person decides these, and the proofs show that the code sticks to them. If the lines themselves are wrong, no proof here is
sure to notice. The same goes for two more decisions, in [`code/server/specs/Lib.antt`](../code/server/specs/Lib.antt): only
the owner may save, and which fields a reader sees.

This is part of what the [demo](../code/demo/src/main.rt) prints. The note on Ann's document says "fire Bob":

```text
Ann, the owner: plan, merge in May                       the owner doesn't see the note
Bob, who has a share: plan, merge in May                 Bob sees the document, but not the note
Bob, if the note were kind: plan, merge in May           another note, and the very same answer
Cid, a colleague: no such document                       it wasn't shared with him
Dee, their admin: plan, merge in May, note: fire Bob     an admin sees the note
Eve, another company's admin: no such document           wrong company
Somebody: not signed in                                  no session
Ann, signed out: not signed in                           after signing out, the token is dead
Ann's old token is given to Eve: false                   and nobody else can have it
```

The third line matters most. Bob doesn't just fail to see the note: his answer **does not depend** on what it says.
Otherwise he could work it out from small signs.

</details>

## 2. How the server answers

Bob shows his **key**, a long secret that he got when he signed in. So the server knows who is asking.
It then answers as if everything hidden from Bob weren't there. That is proved.

![A key tells who asks, the rules filter all documents, and what the answer says depends only on what is left](img/answer.svg)

The server's **diary** is where it writes down who asked for what.

## 3. What a promise looks like

This is the server's most important promise, in plain words:

![What the server answers is the right answer to Bob's question, using only what Bob may see](img/formula.svg)

It doesn't list what must not happen. It says what the answer **is**. That leaves far less room for something forgotten.

<details>
<summary><b>In technical words</b></summary>

This is how it looks in the code. The function is `respond` in [`code/server/src/lib.rt`](../code/server/src/lib.rt):

```rust
pub fn respond(caller: &User, db: &[Doc], request: &Req) -> Resp
    ensures { result ≡ specs.answer (specs.view caller.now db.now) request.now }
```

`ensures` means "I promise", `≡` "is exactly", and `view` is everything that this person may see. The line fixes the *value* of the answer. What a value
doesn't show, such as the time it took or the spare room in a list, stays open.

</details>

## 4. Why every promise is made twice

Remember the slip from the front page, where a search wipes all documents. Somebody can make the same slip twice: in the code,
and in the promise beside it. Then the two agree, and Rattle's checker is content. So there is a second set of promises, kept
apart from the code and written in other words.

![If the same slip is in the code and in the promise beside it, they agree. A second promise, kept apart, disagrees](img/twice.svg)

At first the second set said nothing about this, and the wiped documents went through. Now it does.

<details>
<summary><b>In technical words</b></summary>

The second set is in [`code/claims`](../code/claims/src/lib.rt) and
[`code/service_claims`](../code/service_claims/src/lib.rt). The mistake is `SPEC_WIPE` in
[`tools/plant.py`](../tools/plant.py):

```rust
let reply = read(&user, store, log, what);
if let Req::Search(_) = what {
    store.docs = Vec::new();      // delete everything
}
```

Suppose that somebody made the same mistake in the code and in the promise next to it. Then all hope is on the promises that
are kept apart. In the first version, those said only one thing about a search: if two databases should look the same to a
person, the answers are the same. Deleting everything doesn't break that, since two empty databases do look the same. Nobody
had said what the answer should contain or what becomes of the documents, and no test sent a search through the service. The
proof, the tests and the script all passed.

A promise now covers what a function returns and also everything that it may change. Today both the proof and a test refuse this
mistake.

</details>

## 5. Two mistakes that are hard to see

### The order of a list

Bob searches and gets the documents that he may see. But suppose that the server turns the list round as soon as
it holds over 100 documents, whoever they belong to:

![Bob gets the same three documents, but their order tells him whether there are many others](img/order.svg)

The order looks harmless, so at first it was missing from the second set of promises. Now it is in both.

### The time of an answer

Bob tries to guess somebody's key. The server compares his guess with the real one, letter by letter:

![If the server stops at the first wrong letter, a guess that is nearly right takes longer](img/clock.svg)

If it stops early, its speed depends on how good his guess is. **Rattle's checker doesn't notice this**, because no promise speaks of time. The server in
this project always reads the whole key, and both guesses that were tried took it the same time. That was measured, and not proved.

<details>
<summary><b>In technical words</b></summary>

The order is `SPEC_ORDER` in [`tools/plant.py`](../tools/plant.py), and the time is `EARLY`.

[`tools/timing.py`](../tools/timing.py) builds the server twice, with the real check and with the one that stops early. Both
get all their proofs, and Rattle's default level of optimization. Then it measures 2000 refusals inside one program, with no
network, in milliseconds. These are medians from one laptop:

| Sessions | The check | No byte right | 30 of 32 right | Ratio |
|---|---|---|---|---|
| 2000 tokens that all begin like the nearly right guess | reads all 32 bytes | 88 | 88 | 1.0 |
| | stops at the first wrong byte | 7.7 | 88 | 11 |
| one such token among random ones | reads all 32 bytes | 88 | 88 | 1.0 |
| | stops at the first wrong byte | 7.9 | 8.0 | 1.01 |

The picture shows the first kind, which was made to show the difference. In real use tokens are random, and there the gap was
only about 1 %. Tokens that match a guess by chance can change the time by as much. No real attack was tried. So this shows
that the time depends on a secret, not that a token can be guessed this way in practice.

</details>

## 6. How mistakes were looked for

Each check looks for something else.

![Four checks: Rattle's checker, trial runs, a word search and a review. Each finds something, and misses something else](img/checks.svg)

The word search is a small script. It looks in the code for words that often mean trouble, such as those for keeping something in
memory after an answer has gone out.

Of the 58 mistakes, 10 got past Rattle's checker. The word search pointed at 9 of those. Nothing noticed the last one, the time of
an answer.

<details>
<summary><b>In technical words</b></summary>

- The word search is [`tools/lint.py`](../tools/lint.py). It looks for words such as `static`, which marks memory that outlives a
  request, and for functions that nothing is promised about. It proves nothing.
- [`tools/plant.py`](../tools/plant.py) puts in the 58 mistakes and sees who notices. 7 of the 48 refused ones are marked `weak`: a
  proof refused them, but no test showed any harm, so perhaps a proof merely stopped fitting.
- [`formal/check.sh`](../formal/check.sh) checks the mathematical part with two programs. The second one reads the files of the
  first, so it isn't fully independent.
- The promises about the service went through three rounds of review by an AI model. No mistake was found in the service's code, and
  each round found something in the promises or in the script. An earlier review of the core found a leak through time, which was
  fixed. The changes to the script after the last round haven't been reviewed again.

</details>

## 7. Questions

<details>
<summary><b>Is this a hole in Rattle itself?</b></summary>

No. This project shows what people can forget to promise when they use it. Rattle's authors say themselves
that they claim nothing about time, or about how much memory
is used. The known bugs in Rattle were found by others.

</details>

<details>
<summary><b>What use is a proof, if mistakes still get through?</b></summary>

A lot. 48 of the 58 mistakes were stopped before the program ever ran. And it tells you where to look: at the promises, and at
whether there is a way into the server that they don&#39;t mention.

</details>

<details>
<summary><b>48 of 58, so Rattle stops 83 % of mistakes?</b></summary>

No. The mistakes were made up for this test. Some of them did get through at first. Then the promises were mended, and now they count
as stopped. The number shows that the checks work, not how many real mistakes they would catch.

</details>

<details>
<summary><b>Can I use this server?</b></summary>

No. It has no passwords and no real keys, and keys never expire. A stranger can fill its diary without end. Everything is kept in
memory only. A search finds a document only by its whole title or its whole text. And a program can call the inner part of the
server directly, without any key.

</details>

<details>
<summary><b>How can I check it myself?</b></summary>

The commands are on the [front page](../README.md), under "Run it yourself". A computer checks the proofs, so you needn&#39;t trust
whoever wrote them. But you do have to trust Rattle, which is new and has known bugs, and some of those let a wrong program pass.
What needs human eyes is whether the right thing was promised.

</details>

## 8. For those who want to read the code

<details>
<summary><b>Plain words, and the words in the code</b></summary>

| Here | In the code and in papers |
|---|---|
| a promise | a contract, `ensures` |
| all the promises together | the specification, spec |
| the condition under which a promise holds | `requires` |
| a proof, and the program that checks it | AnTT, its kernel |
| the program was made, so every promise in it is kept | a verdict |
| the rules on who may read what | the policy |
| what Bob may see | the `view` |
| nothing hidden changes what the answer says | noninterference |
| a way for a secret to get out | a channel |
| a key | a token |
| a company that uses the server | a tenant |
| the diary | the log |
| a mistake that was put in on purpose | a planted hole |
| the word search | the lint |

</details>

**[How other languages would stop Bob →](languages.md)**
