#!/usr/bin/env bash
# Fails if expose_secret() is called from a file that DECLASSIFY.md does not list.
# Crude on purpose: a grep is the cheapest guard that still catches the bypass.
cd "$(dirname "$0")"
status=0
while IFS=: read -r file line _; do
  if ! grep -q "^| ${file} " DECLASSIFY.md; then
    echo "UNREGISTERED declassification: ${file}:${line}"
    status=1
  fi
done < <(grep -rn 'expose_secret()' src | grep -v 'fn expose_secret')
[ $status -eq 0 ] && echo "all declassifications registered"
exit $status
