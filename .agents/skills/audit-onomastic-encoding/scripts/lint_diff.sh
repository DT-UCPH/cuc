#!/usr/bin/env bash
# Lint-diff reviewed tablets (annotations/) against a git baseline.
#
# Usage:  lint_diff.sh [git-ref] [file ...]
#   lint_diff.sh                       # HEAD, all changed annotation files
#   lint_diff.sh HEAD~3                # different baseline
#   lint_diff.sh HEAD "KTU 1.4.json"   # specific files
set -euo pipefail

REF="${1:-HEAD}"
shift || true

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

FILES=()
if [ "$#" -gt 0 ]; then
  FILES=("$@")
else
  # `mapfile` is bash 4+; macOS ships bash 3.2, so read the list portably.
  while IFS= read -r line; do
    [ -n "$line" ] && FILES+=("$line")
  done < <(git diff --name-only --diff-filter=d "$REF" -- annotations/ | sed 's#^annotations/##')
fi

if [ "${#FILES[@]}" -eq 0 ]; then
  echo "No changed files under annotations/ versus $REF." >&2
  exit 0
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/base" "$TMP/cur"

for f in "${FILES[@]}"; do
  if git cat-file -e "$REF:annotations/$f" 2>/dev/null; then
    git show "$REF:annotations/$f" > "$TMP/base/$f"
  else
    echo "$f is not in $REF: all its errors count as new." >&2
  fi
  cp "annotations/$f" "$TMP/cur/$f"
done

PY="${PYTHON:-python3}"
for d in base cur; do
  : > "$TMP/$d.txt"
  for f in "$TMP/$d"/*.json; do
    [ -e "$f" ] || continue
    (cd "$ROOT/agent" && "$PY" linter/lint.py "$f") >> "$TMP/$d.txt" 2>&1 || true
  done
  sed -E "s#$TMP/$d/##g; s#(KTU [0-9.]+)\.json:[0-9]+#\1#g" "$TMP/$d.txt" | sort > "$TMP/$d.norm"
done

echo "baseline ($REF): $(grep -c '^ERROR' "$TMP/base.norm" || true) errors"
echo "current:         $(grep -c '^ERROR' "$TMP/cur.norm" || true) errors"

echo
echo "=== NEW errors (regressions) ==="
comm -13 "$TMP/base.norm" "$TMP/cur.norm" | grep '^ERROR' || echo "  (none)"

echo
echo "=== RESOLVED errors ==="
comm -23 "$TMP/base.norm" "$TMP/cur.norm" | grep '^ERROR' || echo "  (none)"

echo
echo "Note: 'Surface X parsed inconsistently' INFO churn and changed"
echo "'choose one of: …' hints are expected when option rows or overrides change."
echo
echo "Both runs read agent/data_sources/*.tsv from the WORKING TREE, so this diff"
echo "isolates the annotation edits. To measure an override-table change, stash it and"
echo "re-run, or lint one tree before and after editing the table."
