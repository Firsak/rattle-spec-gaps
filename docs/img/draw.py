#!/usr/bin/env python3
"""Draws the pictures of the README and the guide as SVG files, next to this script.

    python3 docs/img/draw.py                      in English
    python3 docs/img/draw.py WORDS.json FOLDER    with other words, from a file {"English text": "other text"}

The numbers are those that tools/plant.py reports, so change them here when they change there.
"""
import json
import sys
from html import escape
from pathlib import Path

INK, SOFT, LINE, PALE, PAPER = "#191919", "#666666", "#b8b8b8", "#f1f1f1", "#ffffff"
BLUE, SKY, ORANGE = "#257de0", "#cce3fd", "#f47230"
GOOD, WARN, BAD = "#0aac23", "#fbb315", "#dc3c3d"
FONT = "-apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
WORDS: dict[str, str] = {}

# Holes that tools/plant.py plants, by who notices them.
BY_PROOF, BY_SCRIPT, BY_NOBODY = 48, 9, 1


def say(text: str) -> str:
    return WORDS.get(text, text)


def text(x, y, words, size=17, weight=400, fill=INK, anchor="middle") -> str:
    """Writes one line, or several where the words have a line break."""
    lines = say(words).split("\n")
    return "".join(
        f'<text x="{x}" y="{y + i * size * 1.25:.0f}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}">{escape(line)}</text>' for i, line in enumerate(lines))


def rect(x, y, w, h, fill=PAPER, stroke=INK, r=6, width=2, dash="") -> str:
    dashed = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"{dashed}/>'


def path(d, stroke=INK, width=2.5, fill="none", dash="", arrow=False) -> str:
    extra = (f' stroke-dasharray="{dash}"' if dash else "") + (f' marker-end="url(#{"red" if stroke == BAD else "arrow"})"' if arrow else "")
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"{extra}/>'


def dot(x, y, r, fill) -> str:
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>'


def badge(x, y, kind, r=13) -> str:
    """A round sign: a tick, an exclamation mark or a cross, so that colour is never the only clue."""
    k = r / 13
    if kind == "good":
        return dot(x, y, r, GOOD) + path(f"M{x - 6 * k} {y} l{4 * k} {5 * k} l{8 * k} {-9 * k}", PAPER, 3 * k)
    if kind == "warn":
        return dot(x, y, r, WARN) + path(f"M{x} {y - 6 * k} v{6 * k}", INK, 3 * k) + dot(x, y + 5.5 * k, 1.9 * k, INK)
    return dot(x, y, r, BAD) + path(f"M{x - 5 * k} {y - 5 * k} l{10 * k} {10 * k} M{x + 5 * k} {y - 5 * k} l{-10 * k} {10 * k}", PAPER, 3 * k)


def person(x, y, fill=INK) -> str:
    return dot(x, y, 13, fill) + f'<path d="M{x - 23} {y + 42} a23 24 0 0 1 46 0 z" fill="{fill}"/>'


def sheet(x, y, fill=PAPER, stroke=INK, k=1.0) -> str:
    """A small document."""
    ink = PAPER if fill == BLUE else stroke
    return (rect(x, y, 26 * k, 34 * k, fill, stroke, 3 * k, 1.8)
            + "".join(path(f"M{x + 6 * k} {y + dy * k} h{w * k}", ink, 2 * k) for dy, w in ((10, 14), (17, 14), (24, 9))))


def glass(x, y, stroke=INK) -> str:
    return f'<circle cx="{x}" cy="{y}" r="13" fill="{PAPER}" stroke="{stroke}" stroke-width="3.5"/>' + path(f"M{x + 10} {y + 10} l12 12", stroke, 5)


def page(height, title, body) -> str:
    arrows = "".join(
        f'<marker id="{name}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
        f'<path d="M0 0 L10 5 L0 10 z" fill="{fill}"/></marker>' for name, fill in (("arrow", INK), ("red", BAD)))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 {height}" width="860" height="{height}" role="img" '
            f'aria-label="{escape(say(title), quote=True)}" font-family="{FONT}">'
            f'<defs>{arrows}</defs>'
            f'{rect(1, 1, 858, height - 2, PAPER, "#dedede", 16, 1.5)}{body}</svg>\n')


def access() -> str:
    """One document, and what each of six people gets of it."""
    people = [("Ann", "owner", "part"), ("Bob", "it's shared\nwith him", "part"), ("Dee", "admin", "all"),
              ("Cid", "colleague", "none"), ("Eve", "admin of another\ncompany", "none"), ("Somebody", "no key", "out")]
    out = []
    for i, (name, role, sees) in enumerate(people):
        x = 80 + i * 140
        out += [person(x, 38, BLUE if sees in ("part", "all") else LINE), text(x, 108, name, 20, 700), text(x, 130, role, 15, 400, SOFT)]
        if sees in ("part", "all"):
            out += [rect(x - 54, 176, 108, 142), path(f"M{x - 42} 196 h52", INK, 6), path(f"M{x - 42} 216 h84 M{x - 42} 230 h84 M{x - 42} 244 h56", LINE, 4)]
            if sees == "all":
                out += [rect(x - 46, 262, 92, 46, "#fff3d6", WARN, 4), text(x, 291, "fire Bob", 17, 700)]
        else:
            out += [rect(x - 54, 176, 108, 142, PAPER, LINE, 6, 2, "6 6"),
                    text(x, 240, "no such\ndocument" if sees == "none" else "not\nsigned in", 17, 400, SOFT)]
    return page(340, "One document with a secret note: the owner and Bob see it without the note, their admin sees all, others see nothing", "".join(out))


def answer() -> str:
    """How an answer is made: token, person, view, answer."""
    out = [
        dot(56, 130, 15, INK), dot(56, 130, 6, PAPER), path("M71 130 h36 M96 130 v11 M106 130 v9", INK, 5),
        text(80, 190, "a key", 19, 700), path("M122 130 h40", arrow=True),
        person(200, 108, BLUE), text(200, 190, "Bob", 19, 700), path("M238 130 h40", arrow=True),
    ]
    for n in range(12):
        mine = n in (1, 6, 8)
        out.append(sheet(292 + n % 4 * 36, 66 + n // 4 * 44, BLUE if mine else PALE, INK if mine else LINE))
    out += [
        text(362, 226, "all documents", 19, 700), path("M446 130 h34", arrow=True),
        path("M492 74 L572 114 V146 L492 186 Z", INK, 2.5, SKY), text(532, 226, "the rules", 19, 700),
        path("M582 130 h34", arrow=True), *(sheet(628 + i * 32, 112, BLUE) for i in range(3)),
        text(674, 226, "what Bob\nmay see", 19, 700), path("M730 130 h32", arrow=True),
        path("M774 96 h62 v58 h-36 l-14 16 v-16 h-12 z", INK, 2.5, PAPER), path("M786 116 h38 M786 132 h26", INK, 3.5),
        text(804, 226, "answer", 19, 700),
        path("M628 284 v10 h208 v-10", GOOD, 3), badge(628, 324, "good"),
        text(648, 330, "proved: nothing hidden\nchanges what it says", 17, 400, INK, "start"),
        path("M200 212 v62", LINE, 2.5, dash="2 7"), rect(170, 282, 60, 58, PAPER, INK, 4),
        path("M180 298 h40 M180 311 h40 M180 324 h26", LINE, 4),
        text(246, 306, "one line in the server's\ndiary, every time", 17, 400, INK, "start"),
    ]
    return page(370, "A key tells who asks, the rules filter all documents, and what the answer says depends only on what is left", "".join(out))


# ------------------------------------------------------------------ the examples in five other languages

GREEN_TINT, AMBER_TINT, RED_TINT = "#e2f5e4", "#fff3d6", "#fbe4e4"
CODE = "ui-monospace, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"


def box(x, y, w, words, fill=PAPER, stroke=INK, code=False, h=46, dash="") -> str:
    lines = say(words).count("\n") + 1
    size = 14 if code else 15
    inside = text(x + w / 2, y + h / 2 + 5 - (lines - 1) * size * 0.625, words, size, 400)
    return rect(x, y, w, h, fill, stroke, 7, 2, dash) + (f'<g font-family="{CODE}">{inside}</g>' if code else inside)


def lane(y, label, steps, kind, result) -> str:
    """One way through: what is sent, what it meets, and what comes of it."""
    out, x = [text(28, y, label, 15, 700, INK, "start")], 28
    for i, (words, w, style) in enumerate(steps):
        fill, code = {"plain": (PAPER, False), "code": (PALE, True), "permit": (SKY, False), "stop": (GREEN_TINT, False), "leak": (RED_TINT, False)}[style]
        out.append(box(x, y + 12, w, words, fill, code=code))
        x += w
        out.append(path(f"M{x + 6} {y + 35} h{604 - x if i == len(steps) - 1 else 22}", arrow=True))
        x += 34
    lines = say(result).count("\n")
    return "".join(out) + badge(632, y + 35, kind) + text(654, y + 40 - lines * 10, result, 16, 400, INK, "start")


def heading(name, idea) -> str:
    return text(28, 42, name, 24, 700, INK, "start") + text(28, 68, idea, 17, 400, SOFT, "start")


def way_round(y, words) -> str:
    return path(f"M28 {y - 26} H832", "#dedede", 1.5) + badge(42, y, "warn") + text(66, y + 6, words, 16, 400, INK, "start")


def languages() -> str:
    """What happens in each language if somebody leaves the protection out."""
    names = ["Python", "Rust", "TypeScript", "Go", "C", "Rattle"]
    # `b`: without it the program isn't built. `r`: without it there is a program, and it leaks.
    rows = [("Bob opens somebody\nelse's document", "r:shows only what\nBob may see|b:a permit for\none document|r:a list of the\npermits given|||b:proved"),
            ("Bob types nonsense\nin place of a number", "|b:unchecked text\nhas a label|r:a label, but\nonly on paper|||"),
            ("A new secret goes\nout to everybody", "r:a list of what\nmay go out|b:secrets are\nlocked away|r:a list of what\nmay go out|||b:proved"),
            ("Bob changes what\nhe may not", "r:a list of what\nmay change||r:a list of what\nmay change|||b:a request has\nno place for it"),
            ("Bob's access ends,\nbut he still gets in", "r:old answers\nexpire|r:the permit\nexpires||r:the permit\nexpires||b:proved for\nsigning out"),
            ("A secret gets into\nthe server's diary", "r:the diary keeps\nno content|r:secrets print\nas hidden||||b:proved"),
            ("The server's speed\nhelps Bob guess a key", "|b:no ready-made\nquick compare|||r:always reads\nthe whole key|r:always reads\nthe whole key")]
    ways = ["one place\nforgets the list", "one careless\nfunction", "a forgotten list,\na faked label", "a copy on\nanother machine", "the length of\nthe key", "what nobody\npromised"]
    out = []
    for i, name in enumerate(names):
        out.append(text(250 + i * 109, 42, name, 18, 700))
    for j, (what, cells) in enumerate(rows):
        y = 60 + j * 70
        out.append(text(22, y + 27, what, 15, 700, INK, "start"))
        for i, cell in enumerate(cells.split("|")):
            x = 199 + i * 109
            if not cell:
                out.append(path(f"M{x + 45} {y + 31} h12", LINE, 2.5))
                continue
            built = cell[0] == "b"
            words = cell[2:]
            out += [rect(x, y, 103, 62, GREEN_TINT if built else SKY, "none", 8, 0), badge(x + 51, y + 14, "good", 8) if built else running(x + 51, y + 14),
                    text(x + 51, y + (37 if "\n" in say(words) else 44), words, 13)]
    y = 60 + len(rows) * 70 + 8
    out += [path(f"M22 {y - 4} H846", LINE, 1.5), text(22, y + 24, "How Bob could\nstill get through", 15, 700, INK, "start")]
    out += [text(250 + i * 109, y + 24, words, 13, 400, "#b02a2b") for i, words in enumerate(ways)]
    y += 80
    out += [badge(36, y, "good", 10), text(54, y + 5, "if forgotten: there is no program", 15, 400, INK, "start"),
            running(330, y, 10), text(348, y + 5, "if forgotten: there is one, with a hole", 15, 400, INK, "start"),
            path(f"M668 {y} h12", LINE, 2.5), text(688, y + 5, "no example here", 15, 400, INK, "start")]
    return page(y + 30, "Seven attacks in six languages: what each does against them, and whether there is a program if that is forgotten", "".join(out))


def running(x, y, r=8) -> str:
    """The sign for a protection that works while the program runs."""
    return dot(x, y, r, BLUE) + f'<path d="M{x - r * .3:.1f} {y - r * .5:.1f} L{x + r * .55:.1f} {y} L{x - r * .3:.1f} {y + r * .5:.1f} z" fill="{PAPER}"/>'


def fields(x, y, names) -> str:
    """The fields of a document, one below the other. A leading `!` marks a secret, and `?` one that leaks."""
    out = []
    for i, name in enumerate(names):
        fill, stroke = {"!": (AMBER_TINT, WARN), "?": (RED_TINT, BAD)}.get(name[0], (PAPER, INK))
        out.append(box(x, y + i * 32, 118, name.lstrip("!?"), fill, stroke, h=27))
    return "".join(out)


def python() -> str:
    out = [heading("Python", "Say which fields may go out, not which may not"),
           fields(28, 150, ["title", "text", "!note", "!new: salary"]), text(87, 136, "the document", 15, 400, SOFT),
           path("M156 196 C 180 180, 190 150, 214 146", arrow=True), path("M156 226 C 180 240, 190 286, 214 290", arrow=True),
           text(302, 112, "a list of forbidden fields", 15, 700), box(222, 122, 160, "all but the note"), path("M390 145 h34", arrow=True),
           fields(434, 98, ["title", "text", "?new: salary"]), path("M560 145 h44", arrow=True), badge(632, 145, "bad"), text(654, 150, "the new field leaks", 16, 400, INK, "start"),
           text(302, 256, "a list of allowed fields", 15, 700), box(222, 266, 160, "title and text", GREEN_TINT), path("M390 289 h34", arrow=True),
           fields(434, 259, ["title", "text"]), path("M560 289 h44", arrow=True), badge(632, 289, "good"), text(654, 294, "new fields stay in", 16, 400, INK, "start"),
           way_round(368, "Nothing makes the code use the list. If one place forgets it, only a test can notice.")]
    return page(400, "Python: a list of forbidden fields leaks a new field, and a list of allowed fields doesn't", "".join(out))


def rust() -> str:
    permit = ("permit:\nBob, document 2", 134, "permit")
    out = [heading("Rust", "A permit that only the check can make"),
           lane(112, "the honest way", [("the check: may Bob\nread document 2?", 156, "plain"), permit, ("document 2\nis opened", 110, "plain")], "good", "document 2,\nand no other"),
           lane(200, "a home-made permit", [("other code makes\nits own permit", 156, "plain"), ("the compiler refuses:\npermits are locked", 180, "stop")], "good", "there is no program"),
           lane(288, "an old permit", [permit, ("access is\ntaken away", 110, "plain"), ("the permit is\nout of date", 130, "stop")], "good", "refused"),
           lane(376, "a careless function", [permit, ("Bob asks for\ndocument 1", 120, "plain"), ("nobody compares\nthe two numbers", 150, "leak")], "bad", "document 1 leaks"),
           lane(464, "a trick that skips the rules", [("the code forces\nits way round", 150, "plain"), ("a forged permit", 134, "leak")], "bad", "document 1 leaks, unless\nsuch tricks are forbidden")]
    return page(546, "Rust: a permit can't be made by hand or used after access is taken away, but a careless function or a forced way gets round it", "".join(out))


def typescript() -> str:
    fake, form = ("a faked permit", 134, "plain"), ("name: Bob\nhidden: I am an admin", 180, "plain")
    out = [heading("TypeScript", "Its labels are gone when the program runs"),
           text(28, 112, "1. Bob brings a faked permit", 19, 700, BLUE, "start"),
           lane(146, "if a permit is only a label", [fake, ("the compiler:\nfine", 110, "plain"), ("running: labels are\ngone, no check", 160, "leak")], "bad", "Ann's document leaks"),
           lane(234, "if there is a list of the permits given", [fake, ("the compiler:\nfine", 110, "plain"), ("running: it isn't\non the list", 160, "stop")], "good", "refused"),
           path("M28 322 H832", "#dedede", 1.5), text(28, 358, "2. Bob hides something in a form", 19, 700, BLUE, "start"),
           lane(392, "with a list of what is forbidden", [form, ("remove\n\"I am an admin\"", 130, "plain"), ("it was hidden\none level deeper", 144, "leak")], "bad", "Bob becomes an admin"),
           lane(480, "with a list of what is allowed", [form, ("take only\nthe name", 110, "stop")], "good", "Bob stays Bob")]
    return page(562, "TypeScript: a faked permit passes if permits are only labels, and a list of the permits given stops it. A hidden field passes a list of what is forbidden, and a list of what is allowed stops it", "".join(out))


def go() -> str:
    out = [heading("Go", "Access is taken away between the check and the read")]
    for y, label, first, last, good, result in ((150, "check, then read", "may Bob read?\nyes", "read", False, "it leaked in 2942\nof 3000 set-up trials"),
                                                (322, "a permit with a version", "yes, and it is\nversion 1", "version 1 ≠ 2", True, "0 of 3000")):
        out += [text(28, y - 30, label, 15, 700, INK, "start"), path(f"M150 {y + 23} H604", LINE, 2.5, arrow=True), box(28, y, 122, first), box(446, y, 122, last, GREEN_TINT if good else RED_TINT),
                dot(298, y + 23, 7, INK), path(f"M298 {y + 30} v22", INK, 2), text(298, y + 70, "an admin takes Bob's access away,\nthen writes a new secret", 15, 400, SOFT),
                badge(632, y + 23, "good" if good else "bad"), text(654, y + (28 if good else 18), result, 16, 400, INK, "start")]
    out.append(way_round(452, "This lock works on one machine. Caches and copies elsewhere need more than that."))
    return page(484, "Go: when access is taken away between check and read, 2942 of 3000 staged tries leaked, and with a version in the permit none did", "".join(out))


def c() -> str:
    out = [heading("C", "How long does a wrong guess take?")]
    for y, label, seen, found, good, result in ((130, "stop at the first wrong letter", 3, "k7Qz", False, "found the first 4\nletters by the clock"),
                                                (258, "always read them all", 8, "fxGN", True, "found nothing")):
        out.append(text(28, y - 12, label, 15, 700, INK, "start"))
        for i, (real, guess) in enumerate(zip("k7Qz9xLm", "k7aaaaaa")):
            read = i < seen
            fill = PALE if not read else GREEN_TINT if real == guess else RED_TINT
            out.append(box(28 + i * 40, y, 34, guess, fill, INK if read else LINE, True, 40, "" if read else "4 4"))
        out += [path(f"M30 {y + 54} H{seen * 40 + 20}", BLUE, 6), text(28, y + 78, "time", 14, 400, SOFT, "start"), path(f"M356 {y + 20} h26", arrow=True),
                text(458, y + 12, "the attack guessed", 14, 400, SOFT), f'<g font-family="{CODE}">{text(458, y + 38, found, 22, 700)}</g>',
                path(f"M530 {y + 20} h74", arrow=True), badge(632, y + 20, "good" if good else "bad"), text(654, y + (25 if good else 15), result, 16, 400, INK, "start")]
    out += [text(28, 372, "The real word starts with k7Qz. Each step was slowed down on purpose, to make the effect easy to see.", 15, 400, SOFT, "start"),
            way_round(420, "The length can still show, and a compiler may put the early stop back in.")]
    return page(452, "C: a comparison that stops early gave away 4 letters through time, and one that reads everything gave away none", "".join(out))


# ------------------------------------------------------------------ the story on the front page

def story() -> str:
    """Ann's plan, the secret note on it, and Bob."""
    out = [
        person(120, 84, BLUE), text(120, 156, "Ann", 22, 700), text(120, 182, "wrote the plan and\nshared it with Bob", 16, 400, SOFT),
        path("M196 116 h84", arrow=True),
        rect(304, 34, 252, 232, PAPER, INK, 8, 2.5), text(326, 72, "Plan", 22, 700, INK, "start"), text(326, 102, "We merge in May.", 17, 400, INK, "start"),
        path("M326 126 h180 M326 142 h140", LINE, 4),
        f'<g transform="rotate(-3 430 208)">{rect(330, 166, 200, 84, "#ffe9a8", WARN, 4, 2)}{text(430, 192, "secret note, for admins", 14, 400, SOFT)}{text(430, 224, "Fire Bob", 24, 700)}</g>',
        path("M576 116 h84", arrow=True),
        person(740, 84, BLUE), text(740, 156, "Bob", 22, 700),
        badge(672, 190, "good"), text(694, 196, "may read the plan", 16, 400, INK, "start"),
        badge(672, 224, "bad"), text(694, 230, "must never learn\nof the note", 16, 400, INK, "start"),
    ]
    return page(300, "Ann shares a plan with Bob. A secret note on it, for admins only, says: fire Bob. Bob must never learn of it", "".join(out))


def promise() -> str:
    """What Rattle adds to an ordinary program."""
    out = [
        text(28, 44, "An ordinary program", 18, 700, INK, "start"),
        box(28, 60, 150, "code", h=60), path("M186 90 h40", arrow=True), box(234, 60, 200, "tests:\na few cases", h=60), path("M442 90 h52", arrow=True),
        badge(520, 90, "warn"), text(544, 96, "a mistake can hide in an untried case", 16, 400, INK, "start"),
        path("M28 154 H832", "#dedede", 1.5),
        text(28, 194, "A program in Rattle", 18, 700, INK, "start"),
        box(28, 210, 150, "code", h=50), box(28, 270, 150, "a promise:\nBob never learns\nof the note", SKY, h=76),
        path("M186 236 C 205 240, 210 262, 226 268 M186 308 C 205 304, 210 290, 226 284"),
        box(234, 240, 200, "a checker:\nevery possible case", GREEN_TINT, h=72),
        path("M442 264 C 462 258, 470 246, 494 242", arrow=True), path("M442 290 C 462 296, 470 310, 494 314", arrow=True),
        badge(520, 242, "good"), text(544, 248, "promise kept: the program is built", 16, 400, INK, "start"),
        badge(520, 314, "bad"), text(544, 320, "promise broken: no program is made", 16, 400, INK, "start"),
    ]
    return page(372, "An ordinary program is tested on a few cases. A Rattle program comes with a promise that is checked for every case", "".join(out))


def attack() -> str:
    """One promise, a mistake that breaks it, and one that doesn't."""
    out = [rect(170, 22, 520, 48, SKY, INK, 8, 2), text(430, 53, "The promise: Bob never learns of the note", 19, 700)]
    for x, title, ask, says, kind, verdict in (
            (20, "Mistake 1: Bob is sent the note", "Does Bob learn of the note?", "Yes!", "good", "Stopped. No program is made."),
            (440, "Mistake 2: a search wipes everything", "Does Bob learn of the note?", "No.", "bad", "Let through. This promise says\nnothing about keeping documents.")):
        out += [rect(x, 92, 400, 338, PAPER, "#dedede", 12, 1.5), text(x + 200, 126, title, 18, 700),
                rect(x + 40, 270, 320, 58, PALE, LINE, 8, 1.5), text(x + 56, 292, "the checker asks", 13, 400, SOFT, "start"),
                text(x + 56, 315, ask, 16, 400, INK, "start"), text(x + 344, 315, says, 18, 700, INK, "end"),
                badge(x + 52, 366, kind, 15), text(x + 78, 372, verdict, 17, 700, INK, "start")]
    out += [rect(82, 150, 84, 100, PAPER, INK, 6), path("M94 168 h40", INK, 5), path("M94 184 h60", LINE, 4), rect(90, 200, 68, 36, "#ffe9a8", WARN, 4), text(124, 214, "Fire\nBob", 13, 700),
            path("M176 218 h84", BAD, 3.5, arrow=True), person(310, 172, BLUE), text(310, 240, "Bob", 17, 700)]
    out += [*(sheet(478 + i % 3 * 34, 154 + i // 3 * 44) for i in range(6)), glass(640, 178), path("M606 224 h72", arrow=True),
            *(rect(706 + i % 3 * 34, 154 + i // 3 * 44, 26, 34, PAPER, LINE, 3, 1.8, "4 4") for i in range(6))]
    return page(450, "Sending Bob the note breaks the promise and is stopped. Wiping every document doesn't break that promise and is let through", "".join(out))


def score() -> str:
    """The planted mistakes: stopped by the proof, or past it, and by what way."""
    past = [(4, "a back door to all the documents,\nwhich no promise mentions"), (3, "the answer looks right, but a clue\nto a secret stays behind in memory"),
            (2, "a bad copy, such as one where Bob\nis still in after signing out"), (1, "the server's speed depends on how\nclose Bob's guess of a key is")]
    assert sum(n for n, _ in past) == BY_SCRIPT + BY_NOBODY
    out = [text(160, 48, f"{BY_PROOF} " + say("stopped"), 30, 700), text(160, 74, "the checker refused them", 16, 400, SOFT)]
    out += [dot(48 + i % 8 * 32, 116 + i // 8 * 35, 12, GOOD) for i in range(BY_PROOF)]
    out += [rect(316, 28, 26, 296, INK, INK, 6), text(329, 348, "Rattle's checker", 15, 700),
            text(384, 48, f"{BY_SCRIPT + BY_NOBODY} " + say("got past it"), 30, 700, INK, "start"), text(384, 74, "no promise spoke of these:", 16, 400, SOFT, "start")]
    for row, (n, words) in enumerate(past):
        y = 118 + row * 58
        out += [dot(397 + i * 32, y, 12, BAD) for i in range(n)]
        out.append(text(530, y - 3, words, 17, 400, INK, "start"))
    return page(370, "Of 58 mistakes made on purpose, the checker stopped 48. 10 got past it, since no promise spoke of them", "".join(out))


# ------------------------------------------------------------------ the guide

def formula() -> str:
    """The promise about an answer, in plain words."""
    out = []
    for x, w, words, fill in ((28, 190, "what the server\nanswers", PALE), (296, 250, "the right answer\nto Bob's question", PALE), (556, 276, "using only what\nBob may see", GREEN_TINT)):
        out += [rect(x, 28, w, 84, fill, INK, 8, 2), text(x + w / 2, 64, words, 20, 700)]
    out.append(text(257, 80, "=", 34, 700))
    return page(140, "The promise: what the server answers is the right answer to Bob's question, using only what Bob may see", "".join(out))


def twice() -> str:
    """One slip, in the code and in the promise beside it, against a promise that is kept apart."""
    out = []
    for y, label, sign, promised, fill, kind, result in (
            (62, "The promise beside the code", "=", "promise: a search\nwipes everything", RED_TINT, "warn", "they agree,\nso it goes through"),
            (182, "A second promise, kept apart", "≠", "promise: a search leaves\nthe documents alone", GREEN_TINT, "good", "they don't agree,\nso it is stopped")):
        out += [text(28, y - 18, label, 18, 700, INK, "start"), box(28, y, 210, "code: a search\nwipes everything", RED_TINT, h=60), text(264, y + 41, sign, 32, 700),
                box(290, y, 230, promised, fill, h=60), path(f"M530 {y + 30} h52", arrow=True), badge(612, y + 30, kind, 15), text(638, y + 24, result, 17, 400, INK, "start")]
    return page(268, "If the same slip is in the code and in the promise beside it, they agree. A second promise, kept apart, disagrees", "".join(out))


def order() -> str:
    """The same three documents, in an order that tells how many others there are."""
    out = []
    for x, title, others, letters in ((28, "Few documents on the server", 3, "ABC"), (448, "Over 100 documents on the server", 105, "CBA")):
        out += [rect(x, 20, 384, 282, PAPER, "#dedede", 12, 1.5), text(x + 192, 52, title, 18, 700)]
        for n in range(3 + others):
            mine = n in (0, 2, 5) if others < 10 else n in (7, 40, 77)
            out.append(rect(x + 24 + n % 9 * 16, 72 + n // 9 * 18, 11, 14, BLUE if mine else PALE, INK if mine else LINE, 2, 1.2))
        out += [path(f"M{x + 180} 166 h36", arrow=True), text(x + 300, 92, "what Bob gets", 15, 400, SOFT), rect(x + 226, 106, 134, 120, PAPER, INK, 8)]
        out += [text(x + 252, 139 + i * 34, letter, 21, 700) + path(f"M{x + 274} {132 + i * 34} h66", LINE, 5) for i, letter in enumerate(letters)]
    out += [rect(28 + 24, 262, 14, 18, BLUE, INK, 2, 1.4), text(28 + 48, 277, "Bob may see", 15, 400, INK, "start"), rect(28 + 170, 262, 14, 18, PALE, LINE, 2, 1.4), text(28 + 194, 277, "hidden from Bob", 15, 400, INK, "start"),
            badge(42, 334, "bad"), text(66, 340, "Bob can't see the grey ones. But from the order he can tell that there are many.", 17, 400, INK, "start")]
    return page(366, "Bob gets the same three documents, but their order tells him whether other people have many", "".join(out))


def clock() -> str:
    """How long it takes to refuse a guess, in ms, from tools/timing.py; the scale is 3.4 px for 1 ms."""
    out = []
    for y, title, fill, stops, times in ((40, "A server that stops at the first wrong letter", ORANGE, True, (7.7, 88)), (190, "The server here, which always reads the whole key", BLUE, False, (88, 88))):
        out.append(text(28, y, title, 18, 700, INK, "start"))
        for i, (label, right, ms) in enumerate((("a bad guess", 0, times[0]), ("nearly right", 9, times[1]))):
            top, wide = y + 18 + i * 44, ms * 3.4 - 4
            out.append(text(28, top + 21, label, 16, 400, INK, "start"))
            for k in range(10):
                read = k <= right or not stops
                out.append(rect(136 + k * 27, top, 22, 30, (GREEN_TINT if k < right else RED_TINT) if read else PAPER, INK if read else LINE, 4, 1.8, "" if read else "3 3"))
                if read:
                    cx, cy = 147 + k * 27, top + 15
                    out.append(path(f"M{cx - 5} {cy} l4 4 l7 -8", GOOD, 2.6) if k < right else path(f"M{cx - 4} {cy - 4} l8 8 M{cx + 4} {cy - 4} l-8 8", BAD, 2.6))
            out += [f'<path d="M440 {top + 4} h{wide:.0f} a4 4 0 0 1 4 4 v14 a4 4 0 0 1 -4 4 h{-wide:.0f} z" fill="{fill}"/>',
                    text(f"{450 + ms * 3.4:.0f}", top + 21, f"{ms} " + say("ms"), 16, 700, INK, "start")]
        out.append(path(f"M440 {y + 14} v86", LINE, 1.5))
    out.append(text(28, 326, "Milliseconds for 2000 wrong guesses, in a test that was made to show the difference.\nThe picture shows 10 letters. A real key has 32, and nearly right means 30 of them.", 15, 400, SOFT, "start"))
    return page(368, "If the server stops at the first wrong letter, a guess that is nearly right takes longer. The server here takes about the same time for both", "".join(out))


def checks() -> str:
    """What each check finds, and what it misses."""
    out = [badge(262, 34, "good"), text(284, 40, "finds", 18, 700, INK, "start"), badge(562, 34, "bad"), text(584, 40, "misses", 18, 700, INK, "start")]
    for i, (name, finds, misses) in enumerate((
            ("Rattle's checker", "every broken promise", "what nobody promised,\nor its own bugs"),
            ("18 trial runs", "wrong promises: the right answers\nwere worked out separately", "cases that nobody tried"),
            ("A word search\nin the code", "words that often mean trouble", "anything that isn't on its list"),
            ("A review by\nan AI model", "forgotten promises", "what only a human expert\nwould notice"))):
        y = 62 + i * 76
        out += [rect(20, y, 820, 66, PALE if i % 2 == 0 else PAPER, "none", 10, 0)]
        out += [text(x, y + (28 if "\n" in say(words) else 39), words, 17, weight, INK, "start") for x, words, weight in ((40, name, 700), (250, finds, 400), (550, misses, 400))]
    return page(380, "Four checks: Rattle's checker, trial runs, a word search and a review. Each finds something, and misses something else", "".join(out))


def main() -> None:
    folder = Path(__file__).resolve().parent
    if len(sys.argv) == 3:
        WORDS.update(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
        folder = Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    for draw in (story, promise, attack, score, access, answer, formula, twice, order, clock, checks, languages, python, rust, typescript, go, c):
        (folder / f"{draw.__name__}.svg").write_text(draw(), encoding="utf-8")


if __name__ == "__main__":
    main()
