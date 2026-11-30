#!/bin/sh
# Pull request guards. Usage: scripts/check_commits.sh <base ref>
set -eu
base=$1
# An applied migration must never change: only new files may be added.
changed=$(git diff --name-only --no-renames --diff-filter=a "$base"...HEAD -- db/migrations)
if [ -n "$changed" ]; then
    echo "Applied migrations were changed. Add a new migration instead:" >&2
    echo "$changed" >&2
    exit 1
fi
# Every commit has a single author (CLAUDE.md).
if git log --format=%B "$base"..HEAD | grep -qi '^co-authored-by:'; then
    echo "A commit credits a co-author. Remove the Co-authored-by line." >&2
    exit 1
fi
echo "Migrations and commit authorship are fine."
