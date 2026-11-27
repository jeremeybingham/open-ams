#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# DCO check (D-0011, D-0117): every non-merge commit in BASE..HEAD needs a Signed-off-by trailer.
# Usage: tools/dco-check.sh BASE [HEAD]   e.g. tools/dco-check.sh origin/main
set -euo pipefail
base=${1:?usage: tools/dco-check.sh BASE [HEAD]}
head=${2:-HEAD}

missing=0
while IFS= read -r sha; do
  if [ -z "$(git log -1 --format='%(trailers:key=Signed-off-by,valueonly)' "$sha")" ]; then
    echo "missing Signed-off-by: $(git log -1 --format='%h %s' "$sha")"
    missing=1
  fi
done < <(git rev-list --no-merges "$base..$head")

if [ "$missing" -ne 0 ]; then
  echo "Sign off each commit (git commit -s; fix old ones with git rebase --signoff $base)."
  exit 1
fi
echo "all commits signed off"
