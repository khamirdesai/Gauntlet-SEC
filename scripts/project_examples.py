"""Export the three paired examples on the project homepage using the fixed generator."""

import json
import sys
from pathlib import Path

src = (
    Path(__file__).resolve().parents[1]
    / "tasks_out/final-v4/t02a-click/environment/repo/src"
)
sys.path.insert(0, str(src))
import click

assert Path(click.__file__).resolve().is_relative_to(src.resolve())
from live_runner.generator import policy, reference_a, reference_b, reference_fault

p = policy(17, "strict")


def evaluate(fn, text):
    env = {}
    exec(fn(p), env)
    try:
        return list(env["IntListType"]().convert(text, None, None))
    except click.BadParameter:
        return None


rows = []
for text in ["4, 2, 3", "+4, 2, 3", "4, 2, 4"]:
    a, b, f = [evaluate(fn, text) for fn in (reference_a, reference_b, reference_fault)]
    assert a == b
    rows.append(dict(input=text, reference=a, fault=f))
print(json.dumps(dict(policy=p, examples=rows), indent=2))
