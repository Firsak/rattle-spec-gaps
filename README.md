# Rattle spec gaps

[Rattle](https://github.com/anthropics/rattle) is a new programming language from Anthropic. A programmer writes down what the
program promises. The computer then checks, with a mathematical
*proof*, that the promise is kept in every possible case.

**So can a proved program still do harm? Yes, if nobody thought of the right promise.** Such a forgotten promise is called a *spec
gap*. Here is how it happens.

## 1. The story

A company keeps its documents on a server. Ann wrote a plan and shared it with Bob. The plan also carries a secret note that
only admins may see.

![Ann shares a plan with Bob. A secret note on it, for admins only, says: fire Bob. Bob must never learn of it](docs/img/story.svg)

## 2. What Rattle does

An ordinary program is tried out on a few examples. In Rattle, the computer refuses to make the program until the promise holds
in every case.

![An ordinary program is tested on a few cases. A Rattle program comes with a promise that is checked for every case](docs/img/promise.svg)

## 3. What it can't do

It can't tell you which promise you forgot. To see this, a server like that was written in Rattle, and mistakes were put into it on
purpose. In the first of these, the server sends Bob the note. In the second, a slip in the code for searching wipes all the documents.

![Sending Bob the note breaks the promise and is stopped. Wiping every document doesn't break that promise and is let through](docs/img/attack.svg)

The server does have a promise against the second one. To be safe, every promise is written twice, and at first this one was missing
from the second set. It is there now.

## 4. The test: 58 mistakes

One at a time, each in its own copy of the server.

![Of 58 mistakes, the checker stopped 48. 10 got past it, since no promise spoke of them](docs/img/score.svg)

The mistakes were made up for this test, so it doesn't tell how many real ones would be caught.

## 5. The lesson

- **Don't only promise what must not happen.** Promise exactly what Bob gets, and what stays as it was.
- **Some things need another check.** The promises here say nothing about time or memory, for example.

## Look further

- **[How other languages would stop Bob →](docs/languages.md)** Python, Rust, TypeScript, Go and C, one picture each.
- **[The guide →](docs/guide.md)** What the server does, the most interesting mistakes, questions and answers, a glossary.

> **This is research, not for real use.** The Rattle code, the proofs, the scripts and the texts were
> written and reviewed by AI models. No human expert has checked them yet.

<details>
<summary><b>Run it yourself</b></summary>

**The quick part.** The examples in other languages, without Rattle. They need python3 ≥ 3.10, node ≥ 22.18, cargo, go ≥ 1.22 and a C compiler:

```bash
cd spec-gap-lab && ./run_all.sh
```

**All of it.** This needs x86-64 Linux with AVX2, [Bazelisk](https://bazel.build/install/bazelisk) installed as `bazel`,
[rustup](https://rustup.rs), gcc, network access, 32 GiB of memory, about 10 GB of disk, and time: the Rattle compiler is built
from source, which took 4 h 48 min here.

```bash
mkdir -p .toolchain/logs
git clone https://github.com/anthropics/rattle.git .toolchain/rattle
git -C .toolchain/rattle checkout 3237c149

# the compiler, once
cd .toolchain/rattle/rattle
(cd ../antt && rustup target add x86_64-unknown-linux-musl)
./bootstrap.sh
cd ../antt && cargo build --release -p antt -p antt-core
cd ../../..

# the checks
tools/rt.sh build //code/demo     # the proof of the whole program; "exit 0" means proved
tools/rt.sh test //code/...       # the tests
tools/lint.py                     # what a proof can't see
formal/check.sh                   # the mathematical part, with two checkers
tools/plant.py                    # all 58 holes
tools/timing.py                   # how long a refusal takes
```

Don't run Rattle or AnTT on code that you don't trust: they give no protection from hostile code, dependencies or build files.

</details>

<details>
<summary><b>What is where</b></summary>

| Folder | What it is |
|---|---|
| [`docs/guide.md`](docs/guide.md) | the guide, for people who don't write proofs |
| [`docs/languages.md`](docs/languages.md) | how five other languages protect, in pictures |
| [`docs/img/draw.py`](docs/img/draw.py) | draws the pictures |
| [`code/service`](code/service), [`code/server`](code/server) | the service in Rattle: the way in, by token, and the core that decides what to show |
| [`code/service_claims`](code/service_claims), [`code/claims`](code/claims) | promises that are written apart from the code |
| [`code/demo`](code/demo) | a program that calls all of it |
| [`formal`](formal) | the same question as pure mathematics, in the proof language AnTT |
| [`tools/plant.py`](tools/plant.py) | plants the 58 holes and sees who notices |
| [`tools/timing.py`](tools/timing.py), [`code/timing`](code/timing) | measure whether the time of a refusal depends on how much of a guess is right |
| [`upstream-checks`](upstream-checks) | checks of bugs in Rattle itself that others had already published |
| [`spec-gap-lab`](spec-gap-lab) | small examples in Python, Rust, TypeScript, Go and C |
| [`claude_docs`](claude_docs) | detailed notes: design, plan, list of bugs, lessons |

</details>

<details>
<summary><b>What this doesn&#39;t claim</b></summary>

- That the service has no holes. What is proved is what the promises say, and no more.
- That a verdict is beyond doubt. It rests on Rattle itself, which is new and has known bugs, some of which let a program pass
  that doesn't do what its source says. One of those is reproduced here.
- That there is a new vulnerability in Rattle. Every Rattle bug in
  [`upstream-issues.md`](claude_docs/upstream-issues.md) comes from public sources. Some of them are reproduced here.
- That the time of an answer is safe. [`tools/timing.py`](tools/timing.py) measures it, and a measurement on one computer is no proof.

What isn't done yet: [`claude_docs/implementation-plan.md`](claude_docs/implementation-plan.md).

</details>

<details>
<summary><b>Notes on the numbers</b></summary>

- For 9 of the 48, a refused proof is all there is, and no test shows the harm: 7 have no such test, and 2 weren't run (one
  never ends, the other reads past the end of a list).
- The one that nothing noticed is a planted token check that stops early, so its time depends on how many bytes are right. The
  service itself reads all of them.
- This isn't a score. The holes were made up for this test, and some went in after they had got through and the promises had been
  mended. The numbers say nothing about holes that nobody thought of.

</details>

## License

[Apache-2.0](LICENSE). `code/sift` is an example from Rattle's own documentation (Copyright 2026 Anthropic PBC, Apache-2.0),
see [NOTICE](NOTICE).
This project is not affiliated with Anthropic.
