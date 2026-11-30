#!/bin/sh
# The organizers' validation matrix on every packaged task: Harbor nop must score 0.0 and oracle 1.0.
#   scripts/validate_matrix.sh [TASKS_DIR]   (default tasks_out/click; needs Docker and harbor 0.25.x)
set -u
TASKS="${1:-tasks_out/click}"
OUT="${OUT:-work/matrix}"
rm -rf "$OUT"; mkdir -p "$OUT"
fail=0
for t in "$TASKS"/*/; do
  name="$(basename "$t")"
  for agent in nop oracle; do
    harbor run -p "$t" -a "$agent" -k 1 -o "$OUT/$agent" --job-name "$name" --no-delete -y -q >/dev/null 2>&1
    reward="$(cat "$OUT/$agent/$name"/*/verifier/reward.txt 2>/dev/null || echo missing)"
    want=$([ "$agent" = nop ] && echo 0.0 || echo 1.0)
    status=$([ "$reward" = "$want" ] && echo ok || echo FAIL)
    [ "$status" = ok ] || fail=1
    printf '%-24s %-6s reward=%-8s expected=%s %s\n' "$name" "$agent" "$reward" "$want" "$status"
  done
done
exit $fail
