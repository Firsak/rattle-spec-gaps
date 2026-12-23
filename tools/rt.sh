#!/bin/bash
# Runs Bazel on this project and prints only what needs an answer. Exits with Bazel's status.
#   tools/rt.sh run //code/server:server.dev     quick, gives no verdict
#   tools/rt.sh build //code/server              the verdict
set -uo pipefail
cd "$(dirname "$0")/.."
log=.toolchain/logs/bazel-last.log
bazel "$@" --color=no --curses=no > "$log" 2>&1
status=$?
grep -v -E '^$|^(Analyzing|Loading|INFO|Computing|\[)' "$log"
echo "exit $status, whole log: $log"
exit $status
