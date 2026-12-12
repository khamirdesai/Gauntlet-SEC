#!/bin/bash
# Oracle: apply the validated reference implementation (reference A) to the starting repository.
set -euo pipefail
cd /repo
git apply --whitespace=nowarn /solution/reference.patch
