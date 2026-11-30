"""Entry point of bin/gx, the only way an externally driven agent acts on its trial container."""
from __future__ import annotations

import sys

from gauntlet.runner.local import TrialError, exec_command, finish


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 2:
        print("usage: gx RUN_ID 'command' | gx RUN_ID --finish 'summary'", file=sys.stderr)
        return 2
    run_id, rest = args[0], args[1:]
    try:
        if rest[0] == "--finish":
            result = finish(run_id, " ".join(rest[1:]))
            print("Run finished. The attempt has been submitted for evaluation." if result
                  else "Run finished (evaluation could not complete; this is recorded).")
            return 0
        code, output = exec_command(run_id, " ".join(rest))
        print(output)
        return 0 if code == 0 else 1
    except TrialError as exc:
        print(f"environment error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
