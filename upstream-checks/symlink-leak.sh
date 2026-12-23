#!/usr/bin/env bash
# U40, issue #1517: `antt check` quotes the start of a file that a module's symlink points to.
# In CI, a pull request that adds such a link would print a secret of the runner into a public log.
# Uses a made-up secret in a temporary folder. Exit code 0 if the leak is there, 1 if it is gone.
set -uo pipefail
ANTT=$(realpath "$(dirname "$0")/../.toolchain/rattle/antt/target/release/antt")
DIR=$(mktemp -d)
trap 'rm -rf "$DIR"' EXIT
mkdir -p "$DIR/project/src" "$DIR/outside" "$DIR/cache"
echo 'FAKE_TOKEN_not_a_real_secret_1517' > "$DIR/outside/token"
echo '{ "name": "victim" }' > "$DIR/project/antt-project.json"
echo 'pub mod Leak' > "$DIR/project/src/Lib.antt"
ln -s "$DIR/outside/token" "$DIR/project/src/Leak.antt"
OUT=$(ANTT_CACHE_DIR="$DIR/cache" "$ANTT" check "$DIR/project" 2>&1)
if grep -o 'FAKE_TOKEN[A-Za-z0-9_]*' <<< "$OUT" | sort | uniq -c; then
    echo "leak confirmed: the file outside the project is quoted"
else
    echo "no leak:"; head -5 <<< "$OUT"; exit 1
fi
