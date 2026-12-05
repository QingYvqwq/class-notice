#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 1 ]]; then
  echo "Usage: $0 feature-name"
  exit 1
fi
git status --short
git switch -c "feature/$1"
echo "Created branch feature/$1"
