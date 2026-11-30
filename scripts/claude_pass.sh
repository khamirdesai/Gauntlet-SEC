#!/bin/sh
# One pass of the Claude (outbox) generate run on pallets/click; prints the pending requests as workflow args.
cd "$(dirname "$0")/.." || exit 1
export GAUNTLET_RUN_LABEL=claude GAUNTLET_WORK_DIR="$PWD/work/claude"
.venv/bin/gauntlet generate --repo repos/click --sha cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --n 7 --seed 7 \
  --templates T01,T02,T03,T04,T05,T06,T07 >> work/generate-click-claude.log 2>&1
echo "exit $?" >> work/generate-click-claude.log
.venv/bin/gauntlet llm pending --json 2>/dev/null | python3 -c "
import json,sys;d=json.load(sys.stdin)
print(json.dumps([{'key':x['key'],'model':x['model'],'params':{'purpose':x['params']['purpose'],'round':x['params'].get('round', x['params'].get('attempt')),'task':x['params']['task']},'prompt':x['prompt'],'answer':x['answer']} for x in d]))" > work/claude-pending.json
python3 -c "import json;d=json.load(open('work/claude-pending.json'));print(len(d),'pending:',sorted((x['params']['task'],x['params']['purpose'],x['params']['round']) for x in d))"
grep -E "SHIPPED|DISCARDED|SHIP:" work/generate-click-claude.log | tail -8
