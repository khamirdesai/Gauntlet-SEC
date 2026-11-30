#!/bin/sh
# Squash the starting repository into a single deterministic commit (SPEC 3.8, D8). Runs at image build time in
# /repo; the same function computes the expected commit hash on the host (gauntlet/hardening/squash.py).
set -e
cd "${1:-/repo}"
# the build runs as root on a tree owned by the agent user
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0="*"
rm -rf .git
git init -q
git config core.fileMode true
cat "${GAUNTLET_DIR:-/opt/gauntlet}/git-exclude" >> .git/info/exclude
git add -A
GIT_AUTHOR_NAME="Gauntlet" GIT_AUTHOR_EMAIL="gauntlet@example.invalid" GIT_AUTHOR_DATE="2026-01-01T00:00:00+0000" \
GIT_COMMITTER_NAME="Gauntlet" GIT_COMMITTER_EMAIL="gauntlet@example.invalid" GIT_COMMITTER_DATE="2026-01-01T00:00:00+0000" \
  git -c commit.gpgsign=false commit -q -m "$(cat "${GAUNTLET_DIR:-/opt/gauntlet}/commit-message")"
git rev-parse HEAD
