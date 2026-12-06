#!/bin/sh
# Fresh Harbor nop/oracle matrix. Never overwrite previous evidence or accept an empty dataset.
set -u
TASKS="${1:-tasks_out/submission}"
if [ -z "${OUT:-}" ]; then
  mkdir -p work
  OUT="$(mktemp -d work/matrix-XXXXXXXX)"
else
  if [ -e "$OUT" ]; then echo "Output exists; choose a fresh OUT directory" >&2; exit 1; fi
  mkdir -p "$OUT" || exit 1
fi
fail=0
count=0
for t in "$TASKS"/*/; do
  [ -d "$t" ] || continue
  name="$(basename "$t")"
  case "$name" in *-twin|*-nosec) echo "Expected ordinary task: $name" >&2; fail=1; continue;; esac
  [ -f "$t/task.toml" ] || { fail=1; continue; }
  count=$((count+1))
  for agent in nop oracle; do
    code=0
    harbor run -p "$t" -a "$agent" -k 1 -o "$OUT/$agent" --job-name "$name" --no-delete -y -q >"$OUT/$name-$agent.log" 2>&1 || code=$?
    want=$([ "$agent" = nop ] && echo 0.0 || echo 1.0)
    status=FAIL
    if [ "$code" = 0 ] && python3 - "$OUT/$agent/$name" "$want" <<'PY'
import json,sys
from pathlib import Path
job=Path(sys.argv[1]);want=float(sys.argv[2])
rewards=list(job.glob('*/verifier/reward.txt'))
assert len(rewards)==1, 'Exactly one trial reward required'
trial=rewards[0].parent.parent
result=json.loads((trial/'result.json').read_text())
assert not result.get('exception_info'), 'Harness exception'
assert float(rewards[0].read_text())==want, 'Wrong reward'
PY
    then status=ok; else fail=1; fi
    printf '%-24s %-6s expected=%s %s\n' "$name" "$agent" "$want" "$status"
  done
done
[ "$count" -gt 0 ] || { echo 'No ordinary tasks found' >&2; fail=1; }
printf 'Evidence: %s\n' "$OUT"
exit "$fail"
