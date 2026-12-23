#!/bin/bash
# Reproduces three reports about the compiler: U20, U21 and U23 in claude_docs/upstream-issues.md.
# Needs the built compiler and Bazel. Exits with 0 if each still behaves as noted there.
set -uo pipefail
cd "$(dirname "$0")/.."
folder=upstream-checks/compiler log=.toolchain/logs/upstream.log
failed=0

expect() { # NAME WANTED GOT
  if [ "$2" = "$3" ]; then echo "ok    $1: $3"; else echo "OTHER $1: wanted '$2', got '$3'"; failed=1; fi
}

if ! bazel build --color=no --curses=no "//$folder/shadow" "//$folder/binding" "//$folder/narrow" \
  "//$folder/narrow:narrow.unproved" "//$folder/narrow_plain:narrow_plain.unproved" > "$log" 2>&1; then
  echo "these should all build, see $log" >&2
  exit 1
fi
run() { timeout 10 "bazel-bin/$folder/$1"; }
expect "U20, proved: a Vec method wins over the trait's" "method 2 trait 1" "$(run shadow/shadow)"
expect "U23, proved: a new name in a match takes every value" "1 1 1, meant 1 2 3" "$(run binding/binding)"
expect "U21, Rust dialect, proved: right" "1 0 0 1" "$(run narrow/narrow)"
expect "U21, Rust dialect, unproved: right" "1 0 0 1" "$(run narrow/narrow.unproved)"
expect "U21, plain Rattle, unproved: wrong, as reported" "65536 1 32768 65535" "$(run narrow_plain/narrow_plain.unproved)"

# The cast of 65536 to u16 is what is wrong there, so a proved build refuses the program.
refused=$(bazel build --color=no --curses=no "//$folder/narrow_plain" 2>&1)
expect "U21, plain Rattle, proved: refused at the casts" "1 4" \
  "$? $(grep -c -E 'goal cast-result, line [0-9]+ : args\.a < \(2 \^ 16\)' <<< "$refused")"
exit $failed
