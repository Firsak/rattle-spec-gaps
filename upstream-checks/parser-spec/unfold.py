"""Writes src/Unfold.antt: every definition that Rattle's grammar computes with, so that a proof can run the grammar.

AnTT keeps definitions shut until a proof names them. The list is read from the upstream sources, so that it can't be
out of date silently: run this again after an update of `.toolchain/rattle`.
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOUNTS = HERE / "../../.toolchain/rattle/rattle/reference/mounts"
SOURCES = {"syntax": "Rattle.syntax.specs", "lemmas": "RattleLemmas", "base": "Rattle.base.specs"}
DEFINITION = re.compile(r"^unfoldable pub ([^\s:]+)(?: \{[^}]*\})? :", re.M)


def wrapped(names: list[str], indent: str) -> str:
    lines, line = [], indent
    for name in names:
        if len(line) + len(name) > 110:
            lines.append(line.rstrip())
            line = indent
        line += name + ", "
    return "\n".join([*lines, line.rstrip(", ")])


uses, aliases, seen = [], [], {}
for mount, library in SOURCES.items():
    root = MOUNTS / mount / "src"
    for path in sorted(root.rglob("*.antt")):
        module = f"{library}.{'.'.join(path.relative_to(root).with_suffix('').parts)}"
        names = []
        for name in DEFINITION.findall(path.read_text(encoding="utf-8")):
            alias = name if name not in seen else f"{name}-in-{path.stem}"
            seen[name] = module
            names.append(name if alias == name else f"{name} as {alias}")
            aliases.append(alias)
        if names:
            uses.append(f"unfoldable pub from {module} use\n{wrapped(names, '    ')}")

(HERE / "src/Unfold.antt").write_text(
    "-- Written by unfold.py. Do not edit.\n"
    + "\n".join(uses)
    + "\n\npub unfolding Grammar = (\n" + wrapped(aliases, "    ") + "\n)\n",
    encoding="utf-8",
)
print(len(aliases), "definitions")
