#!/usr/bin/env bash
# The verdict on the proofs: from source, with no cache and no axioms, and then again by AnTT's second kernel.
# Usage: formal/check.sh           exit code 0 only if both accept every theorem.
set -euo pipefail
cd "$(dirname "$0")"
BIN=$(realpath ../.toolchain/rattle/antt/target/release)

# Neither a hole nor an axiom may stand in the sources.
if grep -nE '^\s*((pub|abbrev|unfoldable|instance) )*axiom |(^|[ (,;=])\?[a-z]' src/*.antt; then
    echo "a hole or an axiom is left" >&2
    exit 1
fi

CACHE=$(mktemp -d)
trap 'rm -rf "$CACHE"' EXIT
ANTT_CACHE_DIR="$CACHE" "$BIN/antt" check src

# The second kernel has no elaborator. It reads what the first check wrote, and rests on no axiom unless told to.
# It is asked for by name for every cell, every survivor, and what the contract gives.
shows=()
count=0
for module in Matrix Survivors ContractProofs Only; do
    while read -r name; do
        shows+=(--show "overlay.$module.$name")
        count=$((count + 1))
    done < <(grep -oE '^pub ([A-Z]+[0-9]*-[A-Za-z0-9-]+|[a-z][a-z_]+(_[a-zA-Z]+)+) :' "src/$module.antt" | awk '{ print $2 }')
done
OUT="$CACHE/shown.txt"
"$BIN/antt-core" --allow-native-ext nat --hashes "${shows[@]}" "$CACHE" > "$OUT" || { tail -20 "$OUT"; exit 1; }
tail -1 "$OUT"
echo "second kernel: $count theorems checked"
