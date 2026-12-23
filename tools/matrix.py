"""Prints the proven matrix from the signatures in formal/src/Matrix.antt, and compares it with the sampled one.

    python3 tools/matrix.py                  the proven matrix, as a Markdown table
    python3 tools/matrix.py --compare FILE   also compare with the output of spec-gap-lab/python/matrix.py

It only reads signatures. That they are proved is for `formal/check.sh` to say.
Exit code: 0 if the matrix is complete and every difference is listed in EXPECTED, 1 otherwise.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPECS = ["W1", "W2", "W3", "NIw", "NI", "NIm", "NIl", "FRESH", "MA", "NIp", "WIT", "STP"]
ROWS = {
    "REF": "reference", "S01": "BOLA: tenant, not owner", "S02": "admin skips the tenant",
    "S03": "blacklist projection", "S04": "mass assignment", "S05": "403 against 404",
    "S06": "total counts hidden rows", "S07": "order by a hidden field", "S08": "titles in the log",
    "S09": "cache key: request only", "S17": "deny all", "S21": "cache survives writes",
    "S22": "cache key: user id only", "S23": "PATCH copies the note to the title",
    "P1": "policy: tenants not apart", "P2": "policy: share shows the note",
    "P3": "policy: no permit", "P4": "policy: owner rule always true",
}
# Cells where sampling and proof are known to differ, with the reason.
EXPECTED = {
    ("S22", "NIm"): "the Python generator never lets one id ask with two roles, so it can't meet the history that the proof gives",
}
SIGNATURE = re.compile(r"^pub (REF|S\d\d|P\d)-(\w+) : (¬ )?(\w+) (.+)$", re.M)


def subject(row: str) -> str:
    """The server that a row is about, as its signatures must name it."""
    if row == "REF":
        return "reference docs"
    return f"reference {row.lower()}" if row.startswith("P") else row.lower()


def proven(path: Path) -> dict[tuple[str, str], bool]:
    """Maps each cell to True if the specification is refuted there. A mislabelled signature is an error."""
    cells: dict[tuple[str, str], bool] = {}
    for row, spec, negated, stated, args in SIGNATURE.findall(path.read_text(encoding="utf-8")):
        if spec != stated:
            sys.exit(f"{row}-{spec} states {stated}")
        about = "docs" if row == "REF" else row.lower()
        if spec == "STP":
            wanted = {about}
        else:
            name = subject(row)
            server = f"({name})" if " " in name else name
            policy = row.lower() if row.startswith("P") else "docs"
            wanted = {server, f"{policy} {server}"}
        if args.strip() not in wanted:
            sys.exit(f"{row}-{spec} is about `{args}`, not {sorted(wanted)}")
        if (row, spec) in cells:
            sys.exit(f"{row}-{spec} is stated twice")
        cells[row, spec] = bool(negated)
    # The code twins keep the reference's policy, so the policy column is the reference's.
    for row in ROWS:
        if row.startswith("S"):
            cells[row, "STP"] = cells["REF", "STP"]
    return cells


def sampled(path: Path) -> dict[tuple[str, str], bool]:
    """Reads the table that the Python version prints."""
    cells = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        marks = line.split()[-len(SPECS):]
        if len(marks) == len(SPECS) and set(marks) <= {".", "X"}:
            row = "REF" if line.startswith("reference") else line.split()[0]
            cells.update({(row, spec): mark == "X" for spec, mark in zip(SPECS, marks)})
    return cells


def main() -> int:
    cells = proven(ROOT / "formal/src/Matrix.antt")
    missing = [f"{row}-{spec}" for row in ROWS for spec in SPECS if (row, spec) not in cells]
    if missing:
        print("missing cells:", ", ".join(missing))
        return 1
    print("| | " + " | ".join(SPECS) + " |")
    print("|---|" + ":-:|" * len(SPECS))
    for row, title in ROWS.items():
        print(f"| **{row}** {title} | " + " | ".join("**X**" if cells[row, s] else "·" for s in SPECS) + " |")
    refuted = sum(cells.values())
    print(f"\n{len(cells)} cells: {refuted} refuted, {len(cells) - refuted} proved.")
    if len(sys.argv) == 3 and sys.argv[1] == "--compare":
        other = sampled(Path(sys.argv[2]))
        if other.keys() != cells.keys():
            print("the two tables have different cells:", sorted(other.keys() ^ cells.keys()))
            return 1
        found = {cell for cell in cells if cells[cell] != other[cell]}
        for cell in sorted(found | EXPECTED.keys()):
            print(f"{'-'.join(cell)}: proof {'X' if cells[cell] else '.'}, sampling {'X' if other[cell] else '.'}.",
                  EXPECTED.get(cell, "UNEXPECTED"))
        return 0 if found == EXPECTED.keys() else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
