#!/usr/bin/env python3
"""Refuses, in the code of the server and the service, words that go with what a contract can't see. It proves nothing.

It also looks for ways into a crate that no promise in code/claims or code/service_claims calls: public functions and
constants, traits, impls, derives, modules and files, since a hole goes where nothing is said. It knows only those that
somebody thought of, and it sees a call, and not how much is promised.

It is a list of words, so it catches a slip and not a determined author: a capacity can also be left behind with calls
that aren't listed. What settles it is to hand out bytes that were written anew at one place, which is not done yet.

A clause sees a `Vec` as the list of its items, so it says nothing of the capacity, and no clause here mentions a static.
A proved server could put a secret in either one: see CAPACITY and STATIC in tools/plant.py. The same goes for an
allocation of a size that someone else picks, which can abort a `#[total]` function, and for options that skip proofs.
Time isn't looked at: `a && b` and `b && a` have one meaning and may take different times, which only a reader can see.

Usage: tools/lint.py [CRATE FOLDER ...]      Exit status: 0 if there is nothing to report.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CODE = {
    r"static(?!\w)(?<!'static)": "a static outlives the call, and no contract mentions it",
    r"thread_local": "a thread local outlives the call, and no contract mentions it",
    r"clear|truncate|pop\w*|drain|retain\w*|remove|swap_remove|split_off|append": "what was removed leaves its room, which a contract doesn't see",
    r"with_capacity\w*|capacity|try_reserve\w*|reserve\w*|shrink_to\w*|spare_capacity\w*": "a contract doesn't see capacity",
    r"vec!|resize\w*|repeat\w*|zeroed\w*": "an allocation whose size may be somebody's input can abort",
    r"\w*Cell|Atomic\w+|Mutex|RwLock|\w*Once\w*|Lazy\w+|Weak": "a contract doesn't see inside this type",
    r"unsafe|extern|asm": "this needs a proof by hand or an axiom",
    r"print|println|eprint|eprintln|dbg|File|TcpStream|spawn|sleep|unconfined": "the server does no IO and starts no thread",
    r"MaybeUninit|ManuallyDrop|as_ptr|as_mut_ptr|addr\w*": "an address or an unwritten byte is no value of the model",
    r"macro_rules|include\w*!": "this script doesn't see what a macro writes",
}
# The build file may say this, and nothing else about proofs, axioms or dependencies.
LABELS = {"@rattle//bazel:rules.bzl", "//code:logic", "//code:__subpackages__", "@rattle//library/std", ":server",
          "//code/server", ":service"}
BUILD = {
    r"\w*proved\w*": "this decides what is proved, so leave it at its default",
    r"axioms": "an axiom is taken on trust",
    r"const_eval": "this lets a constant or a static run the library's code",
}

# Who promises what, and the impls and derives that somebody has looked at.
PROMISES = {"server": "claims", "service": "service_claims"}
IMPLS = {"Model for Sessions", "Model for Store", "Model for Log"}
DERIVES = {"Drop", "Clone", "Copy"}
# A copy of the sessions would outlive a sign-out, and a copy of the store a save.
ONLY_ONE = {"Session", "Sessions", "Store", "Log"}

# In the order that they are tried at each place: a quote in a comment starts no text, and `//` in a text no comment.
SKIPPED = re.compile(
    r'//[^\n]*|/\*|b?r(#*)".*?"\1|b?"(?:\\.|[^"\\])*"'
    r"|b?'(?:\\[^\n]+?|[^'\\\n])'", re.S)


def strip(text: str) -> str:
    """Blanks comments, texts and characters, and keeps the lines."""
    out, at = [], 0
    while it := SKIPPED.search(text, at):
        end = it.end()
        if it[0] == "/*":
            # These nest.
            depth = 1
            while depth and (mark := re.compile(r"/\*|\*/").search(text, end)):
                depth += 1 if mark[0] == "/*" else -1
                end = mark.end()
            if depth:
                end = len(text)
        out += [text[at:it.start()], " ", "\n" * text.count("\n", it.start(), end)]
        at = end
    return "".join(out) + text[at:]


def check(folder: Path) -> list[str]:
    found = []
    # Tests don't ship, so they may do as they like.
    tests = folder / "src/tests.rt"
    sources = [it for it in sorted((folder / "src").rglob("*")) if it.is_file() and it != tests]
    if not sources:
        return [f"{folder}: there is no code here to look at"]
    if tests.exists() and "#[cfg(test)]\nmod tests;" not in strip((folder / "src/lib.rt").read_text()):
        found.append(f"{tests}: this isn't marked as a test, so it ships")
    build = folder / "BUILD.bazel"
    for label in set(re.findall(r'"([^"\n]*[:/][^"\n]*)"', build.read_text())) - LABELS:
        found.append(f"{build}: `{label}`: nobody has said that the server may use this")
    for path, rules in [*((it, CODE) for it in sources), (build, BUILD)]:
        text = path.read_text()
        lines = (re.sub(r"#[^\n]*", "", text) if rules is BUILD else strip(text)).splitlines()
        for number, line in enumerate(lines, 1):
            for word, why in rules.items():
                for hit in re.finditer(rf"(?<![\w'])(?:{word})(?!\w)", line):
                    found.append(f"{path}:{number}: `{hit[0]}`: {why}")
    return found


def closing(text: str, start: int) -> int:
    """Where the brace that opens at `start` is closed."""
    depth = 0
    for at in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[at], 0)
        if depth == 0:
            return at
    return len(text)


def ways_in(folder: Path) -> list[str]:
    """Everything that another crate could use and that no promise speaks of."""
    path = folder / "src/lib.rt"
    text, found = strip(path.read_text()), []
    promises = folder.parent / PROMISES.get(folder.name, "none") / "src/lib.rt"
    if not promises.exists():
        return [f"{path}:1: `{folder.name}`: there are no promises about this crate"]
    promised = strip(promises.read_text())

    def report(at: int, word: str, why: str) -> None:
        found.append(f"{path}:{text.count(chr(10), 0, at) + 1}: `{word}`: {why}")

    for it in sorted((folder / "src").rglob("*")):
        if it.is_file() and it not in (path, folder / "src/tests.rt"):
            found.append(f"{it}:1: `{it.name}`: this looks for ways in only in lib.rt, so keep the code there")
    for hit in re.finditer(r"(?<![\w'])(?:trait(?!\w)|mod\s+(?!tests\s*;)|type(?!\w))", text):
        report(hit.start(), hit[0].split()[-1], "nothing is promised of what this lets others reach")
    # Of what is public, only types, their fields and functions are known here.
    for hit in re.finditer(r"(?<!\w)pub(?!\w)\s*(?:\([^)]*\)\s*)?(\w+)(\s*:(?!:))?", text):
        if hit[1] not in ("struct", "enum", "fn") and not hit[2]:
            report(hit.start(), hit[1], "nothing is promised of what this makes public")
    for hit in re.finditer(r"derive\s*\(([^)]*)\)\s*\](?:\s*#\s*\[[^\]]*\])*\s*(?:pub\s*(?:\([^)]*\)\s*)?)?(?:struct|enum)\s+(\w+)", text):
        for name in sorted(set(re.findall(r"[\w:]+", hit[1])) - ({"Drop"} if hit[2] in ONLY_ONE else DERIVES)):
            report(hit.start(), name, f"nothing is promised of this for `{hit[2]}`")
    blocks = []
    for hit in re.finditer(r"(?<![\w'])impl(?!\w)([^{;]*)\{", text):
        head = " ".join(hit[1].split())
        blocks.append((hit.end() - 1, closing(text, hit.end() - 1), head))
        if re.search(r"(?<!\w)for(?!\w)", head) and head not in IMPLS:
            report(hit.start(), head, "nothing is promised of what this impl does")
        if head.startswith("Model for "):
            body = re.search(rf"struct\s+{head.split()[-1]}\s*\{{", text)
            if body and re.search(r"(?<!\w)pub(?!\w)", text[body.end():closing(text, body.end() - 1)]):
                report(body.start(), head.split()[-1], "a field that is public can be changed from outside")
    for hit in re.finditer(r"(?<!\w)pub\s+(?:\w+\s+)*?fn\s+(\w+)", text):
        owner = next((head for start, end, head in blocks if start < hit.start() < end), None)
        name = f"{owner}::{hit[1]}" if owner else hit[1]
        if not re.search(rf"(?<!fn )(?<![\w.]){'' if owner else f'(?:{folder.name}::)?'}{re.escape(name)}\s*\(", promised):
            report(hit.start(), name, f"no promise in {promises.parent.parent.name} calls this function by its whole name")
    return found


if __name__ == "__main__":
    folders = [Path(it) for it in sys.argv[1:]] or [ROOT / "code/server", ROOT / "code/service"]
    problems = [it for folder in folders for it in check(folder) + ways_in(folder)]
    print("\n".join(problems) or "none of the listed words, and none of the known kinds of ways in without a promise. This proves nothing")
    sys.exit(1 if problems else 0)
