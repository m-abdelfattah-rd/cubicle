#!/usr/bin/env bash
# Atomic git publish: tracked changes only, branch + PR. Requires git and gh auth.
# Usage: scripts/publish.sh branch 'title' path [path ...]
set -euo pipefail
branch=${1:?branch required}; title=${2:?title required}; shift 2
[ "$#" -gt 0 ] || { echo 'no file paths supplied' >&2; exit 2; }
case "$branch" in main|master|'') echo 'refusing default branch' >&2; exit 2;; esac
git check-ref-format --branch "$branch"
[ -z "$(git diff --cached --name-only)" ] || { echo 'index must be empty' >&2; exit 2; }
for p in "$@"; do [ -f "$p" ] || { echo "file missing: $p" >&2; exit 2; }; done
git switch -C "$branch"
git add -- "$@"
# Git commit is atomic: never attempt one commit per file.
git diff --cached --quiet && { echo 'no changes' >&2; exit 2; }
git commit -m "$title"
local_sha=$(git rev-parse HEAD)
verified=0
for attempt in 1 2 3; do
  if git push -u origin "$branch"; then
    remote_sha=$(git ls-remote origin "refs/heads/$branch" | cut -f1)
    if [ "$remote_sha" = "$local_sha" ]; then verified=1; break; fi
    echo 'remote SHA mismatch' >&2
  fi
  [ "$attempt" -eq 3 ] && break
  # Only rebase when the remote branch exists; conflicts stop, never overwrite.
  remote_sha=$(git ls-remote origin "refs/heads/$branch" | cut -f1) || remote_sha=''
  if [ -n "$remote_sha" ]; then
    git fetch origin "$branch"
    git rebase "origin/$branch" || { git rebase --abort; exit 1; }
    local_sha=$(git rev-parse HEAD)
  fi
  sleep $((attempt * 2))
done
[ "$verified" -eq 1 ] || { echo 'publish failed: local complete commit retained, remote not verified; no PR opened' >&2; exit 1; }
printf 'verified remote SHA %s\n' "$local_sha"
gh pr create --base main --head "$branch" --title "$title" --body 'Verified atomic batch. Review checks before merging.'
