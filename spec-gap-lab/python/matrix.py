"""Mutation matrix: which specification catches which vulnerable twin.

    python3 matrix.py            # text table + one counterexample per row
    python3 matrix.py --md       # markdown table (used by run_all.sh)

X = killed (spec found a counterexample), . = survived (spec says "all good").
The reference row must be all dots, otherwise a spec is wrong.
"""
import random
import sys
import zlib

from lab.handlers import ALL, Api
from lab.specs import SPECS


def seed(*names):
    return zlib.crc32("|".join(names).encode())


def main(md=False):
    rows, examples = [], {}
    for api in ALL:
        cells = []
        for key, _, fn in SPECS:
            cex = fn(api, random.Random(seed(api.__name__, key)))
            cells.append("X" if cex else ".")
            if cex and api.__name__ not in examples:
                examples[api.__name__] = (key, cex)
        rows.append((api, cells))

    keys = [k for k, _, _ in SPECS]
    if md:
        print("| implementation | " + " | ".join(keys) + " |")
        print("|---|" + "---|" * len(keys))
        for api, cells in rows:
            print(f"| {api.name} | " + " | ".join("**X**" if c == "X" else "·" for c in cells) + " |")
    else:
        print(f"{'implementation':42}" + "".join(f"{k:>6}" for k in keys))
        for api, cells in rows:
            print(f"{api.name:42}" + "".join(f"{c:>6}" for c in cells))
    print()
    for api, _ in rows:
        if api is Api:
            continue
        if api.__name__ in examples:
            k, cex = examples[api.__name__]
            print(f"- {api.scenario} first caught by {k}: {cex}")
        else:
            print(f"- {api.scenario}: no spec found a counterexample")

    ref = next(c for a, c in rows if a is Api)
    survivors = [a.name for a, c in rows if a is not Api and "X" not in c]
    ok = set(ref) == {"."} and not survivors
    print()
    print("reference passes every spec:", set(ref) == {"."})
    print("twins that survive EVERY spec:", survivors or "none")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(md="--md" in sys.argv))
