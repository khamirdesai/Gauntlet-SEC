"""Plugins shipped with devtool-cli."""
from __future__ import annotations

import os
from pathlib import Path


def hello(args: list[str]) -> int:
    print("hello", *(args or ["world"]))
    return 0


def stats(args: list[str]) -> int:
    """Print the number of records per kind in the store given by DEVTOOL_STORE."""
    from devtool_cli.store import Store

    path = os.environ.get("DEVTOOL_STORE")
    if not path:
        print("DEVTOOL_STORE is not set")
        return 1
    with Store(Path(path)) as store:
        for kind, count in store.counts_by_kind().items():
            print(f"{kind}: {count}")
    return 0
