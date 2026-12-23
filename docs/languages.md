# How other languages would stop Bob

The [story](../README.md) again: documents on a server, and Bob, who wants more than he may have. Every language has its own means
against that. So the question is: **what if a programmer forgets to use it?**

Three words before the picture. A **permit** is a small object inside the program that says "the check was passed". A **key** is the
long secret by which the server knows who is asking. The **compiler** is the tool that turns code into a program: if it refuses, there
is no program.

![Seven attacks in six languages: what each does against them, and whether there is a program if that is forgotten](img/languages.svg)

**Rattle has one blue cell**, because the promises here say nothing about time: a hasty check of the key gets through. And one dash: the
server is handed the number of a document, and no typed text that it would have to turn into one.

This is what these examples show, not all that a language can do. The small programs are in
[`spec-gap-lab`](../spec-gap-lab), and Rattle's is in [`code`](../code).

<details>
<summary><b>The same in technical words</b></summary>

| In the picture | Technical name | Means used |
|---|---|---|
| Bob opens somebody else's document | BOLA, broken object level authorization | a view (Python), a proof token (Rust), a registry of issued tokens (TypeScript), a contract (Rattle) |
| Bob types nonsense in place of a number | missing input validation | `Untrusted<T>` (Rust), a branded type, checked only by `tsc` (TypeScript) |
| A new secret goes out to everybody | excessive data exposure | a whitelist of fields (Python, TypeScript), private fields (Rust), a contract (Rattle) |
| Bob changes what he may not | mass assignment | a whitelist of fields (Python, TypeScript), a request type without the field (Rattle) |
| Bob's access ends, but he still gets in | stale cache, TOCTOU | an epoch in the cache key (Python) or in the token (Rust, Go), a contract on signing out (Rattle) |
| A secret gets into the server's diary | sensitive data in logs | no content in the log (Python), a redacted `Secret<T>` (Rust), a contract (Rattle) |
| The server's speed helps Bob guess a key | timing attack | a constant-time comparison (C, Rattle), and in Rust a `Secret<T>` without `==` |

</details>

## Python

A secret salary is added to every document. Nobody thinks of adding it to the list of forbidden things.

![Python: A list of allowed fields](img/python.svg)

<details>
<summary><b>Its name, and the code</b></summary>

Known as a *whitelist* against a *blacklist*, or *excessive data exposure*. The Python example also has 17 broken servers and
12 checks that hunt them: see [the results](../spec-gap-lab/RESULTS.md).

Code: [`python/`](../spec-gap-lab/python)

</details>

## Rust

Before a document is read, the check hands out a permit. Ordinary code elsewhere can't make one.

![Rust: A permit](img/rust.svg)

<details>
<summary><b>Its name, and the code</b></summary>

Known as a *capability* or *proof token*, here the type `Authorized`. The careless function is `read_weak`, and the trick is
`unsafe` with `transmute`. Reading somebody else's document by its number is called *BOLA*. The same file also
has a type for raw input, and a secret type that has no `==` and hides its value when printed. A function called `expose_secret` gets round
that one, and only a script looks for it.

Code: [`rust/src/lib.rs`](../spec-gap-lab/rust/src/lib.rs)

</details>

## TypeScript

TypeScript puts labels on things while a program is being written, and throws them away before it runs.

![TypeScript: A list of issued permits](img/typescript.svg)

<details>
<summary><b>Its name, and the code</b></summary>

The label is a *branded type*, and `as any` fakes it. The second half is known as *mass assignment*, and the hiding place is
`__proto__`. The compiler does stop an honest mistake, such as raw text in place of a checked
id, but only if `tsc` is run: `node` drops the types without checking them.

Code: [`ts/demo.ts`](../spec-gap-lab/ts/demo.ts)

</details>

## Go

Two things happen at almost the same time: Bob reads, and an admin takes his access away.

![Go: A version in the permit](img/go.svg)

<details>
<summary><b>Its name, and the code</b></summary>

Known as *TOCTOU*: time of check, time of use. The test makes room for the admin between the check and the read on
purpose, so 2942 isn't how often it happens in real life. The numbers are from one run, and differ a little each time.

Code: [`go/main.go`](../spec-gap-lab/go/main.go)

</details>

## C

The server compares Bob's guess with the real key, letter by letter.

![C: Always read everything](img/c.svg)

<details>
<summary><b>Its name, and the code</b></summary>

Known as a *timing attack*, and the cure as *constant-time comparison*. Both functions give the same answers, so a contract
about answers can't tell them apart. That is why the hole `EARLY` in the Rattle service gets past the proof as well.

Code: [`c/timing.c`](../spec-gap-lab/c/timing.c)

</details>

## Rattle: a proof

![A token, the rules, the answer](img/answer.svg)

The way round it is whatever nobody promised: see [the guide](guide.md).
