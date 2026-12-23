#!/usr/bin/env bash
# The published bugs that AnTT alone can show: the parser's specification (U01 to U07) and the symlink leak (U40).
# Exit code 0 if all are still there. After an update of the toolchain, a failure here is good news: read which.
set -euo pipefail
cd "$(dirname "$0")"
BIN=$(realpath ../.toolchain/rattle/antt/target/release)
python3 parser-spec/unfold.py
CACHE=$(mktemp -d)
trap 'rm -rf "$CACHE"' EXIT
ANTT_CACHE_DIR="$CACHE" "$BIN/antt" check parser-spec/src
shows=()
for name in $(grep -oE '^pub (bug|control)-[a-z-]+' parser-spec/src/Lib.antt | awk '{ print $2 }'); do
    shows+=(--show "parserspec.$name")
done
"$BIN/antt-core" --allow-native-ext nat,char,string --hashes "${shows[@]}" "$CACHE" | tail -1
echo "second kernel: $((${#shows[@]} / 2)) theorems checked"
./symlink-leak.sh
