#!/usr/bin/env python3
"""Measures whether the time of a refusal tells how much of a guessed token is right.

It builds code/timing twice, each time with all proofs: with the real service, which reads all 32 bytes of a token, and
with a copy that stops at the first wrong one (the hole EARLY of tools/plant.py). Both get the verdict, since no contract
speaks of time. Then it runs both and compares the times.

- alike: 2000 sessions whose tokens all begin like the secret one. It is made to show the difference.
- mixed: one session has the secret token, and 1999 have tokens that look random, as they would in real use.

Usage: tools/timing.py [RUNS]     (5 by default; each run measures everything 16 times)
Exit status: 0 if both programs are proved. The numbers depend on the computer, so nothing is asserted about them.
"""
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

from plant import BLIND, COPIES, ROOT

COPY = COPIES / "TIMING"
REAL, EARLY = "reads all 32 bytes", "stops at the first wrong byte"


def build(target: str, to: Path) -> None:
    """Builds a program with its proofs, and puts it where the next build leaves it alone."""
    run = subprocess.run(["bazel", "build", "--color=no", "--curses=no", target], cwd=ROOT, capture_output=True, text=True)
    if run.returncode:
        sys.exit(f"{target} has no verdict:\n{run.stderr[-3000:]}")
    package, name = target.removeprefix("//").split(":")
    to.unlink(missing_ok=True)      # Bazel's files are read-only, and so was the last copy
    shutil.copy(ROOT / "bazel-bin" / package / name, to)
    print(f"proved: {target}")


def spoil() -> None:
    """Copies the service and the program, and makes the check of a token stop early in the copy."""
    for it in ("service", "timing"):
        shutil.copytree(ROOT / "code" / it, COPY / it)
    for file, old, new in BLIND["EARLY"][-1]:
        path = COPY / "service" / file
        text = path.read_text()
        if text.count(old) != 1:
            sys.exit(f"the text to replace in {file} is there {text.count(old)} times")
        path.write_text(text.replace(old, new))
    path = COPY / "timing/BUILD.bazel"
    path.write_text(path.read_text().replace('"//code/service"', '"//code/planted/TIMING/service"'))


def main() -> None:
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    programs = {REAL: ROOT / ".toolchain/timing-real", EARLY: ROOT / ".toolchain/timing-early"}
    shutil.rmtree(COPY, ignore_errors=True)
    try:
        spoil()
        build("//code/timing:timing", programs[REAL])
        build("//code/planted/TIMING/timing:timing", programs[EARLY])
    finally:
        shutil.rmtree(COPY, ignore_errors=True)
        if COPIES.exists() and not any(COPIES.iterdir()):
            COPIES.rmdir()

    times: dict[tuple[str, str, int], list[float]] = {}
    for _ in range(runs):
        for which, program in programs.items():     # they take turns too
            for line in subprocess.run([program], capture_output=True, text=True, check=True).stdout.splitlines():
                who, right, nanos = line.split()
                times.setdefault((who, which, int(right)), []).append(int(nanos) / 1e6)

    print(f"\nMilliseconds for 2000 refusals: the median of {runs * 16}, and the fastest in brackets."
          "\nThe ratio is the median over neighbouring pairs, and half of the pairs lie in the range in brackets.\n")
    print(f"{'sessions':9}{'the token check':32}{'no byte right':>18}{'30 of 32 right':>18}{'ratio':>27}")
    for who in ("alike", "mixed"):
        for which in programs:
            none, nearly = times[who, which, 0], times[who, which, 30]
            cells = [f"{statistics.median(it):.1f} ({min(it):.1f})" for it in (none, nearly)]
            low, middle, high = statistics.quantiles([b / a for a, b in zip(none, nearly)], n=4)
            print(f"{who:9}{which:32}{cells[0]:>18}{cells[1]:>18}{f'{middle:.3f} ({low:.3f} to {high:.3f})':>27}")


if __name__ == "__main__":
    main()
