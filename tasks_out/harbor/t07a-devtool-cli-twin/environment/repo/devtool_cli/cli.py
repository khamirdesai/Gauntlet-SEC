"""devtool command line (argparse)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from devtool_cli import __version__
from devtool_cli.config import DEFAULT_STORE, Config, ConfigError, find_config, load_config
from devtool_cli.fixtures import FixtureError, load_fixture
from devtool_cli.hooks import HookError, run_hook
from devtool_cli.plugins import PluginError, build_registry
from devtool_cli.store import Store


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="devtool", description="Project automation CLI.")
    parser.add_argument("--version", action="version", version=f"devtool {__version__}")
    parser.add_argument("--config", type=Path, help="path to devtool.toml (default: search upwards)")
    sub = parser.add_subparsers(dest="command", required=True)

    plugins = sub.add_parser("plugins", help="list or run plugins").add_subparsers(dest="action", required=True)
    plugins.add_parser("list", help="list registered plugins")
    run = plugins.add_parser("run", help="run a plugin")
    run.add_argument("name")
    run.add_argument("args", nargs=argparse.REMAINDER)

    hooks = sub.add_parser("hooks", help="run event hooks").add_subparsers(dest="action", required=True)
    hook_run = hooks.add_parser("run", help="run the hook for an event")
    hook_run.add_argument("event")
    hook_run.add_argument("--meta", action="append", default=[], metavar="KEY=VALUE")

    fixtures = sub.add_parser("fixtures", help="fixture files").add_subparsers(dest="action", required=True)
    load = fixtures.add_parser("load", help="load a JSON or CSV fixture")
    load.add_argument("path", type=Path)
    load.add_argument("--into-store", action="store_true", help="add each row as a record (kind = file stem)")

    records = sub.add_parser("records", help="record store").add_subparsers(dest="action", required=True)
    rec_list = records.add_parser("list")
    rec_list.add_argument("--kind")
    rec_add = records.add_parser("add")
    rec_add.add_argument("kind")
    rec_add.add_argument("name")
    rec_add.add_argument("--payload", default="{}", help="JSON object")
    rec_del = records.add_parser("delete")
    rec_del.add_argument("id", type=int)

    purge = sub.add_parser("purge", help="delete old records of one kind")
    purge.add_argument("--kind", required=True)
    purge.add_argument("--older-than", type=int, required=True, metavar="DAYS")
    return parser


def _config(args: argparse.Namespace) -> Config | None:
    path = args.config or find_config(Path.cwd())
    return load_config(path) if path else None


def _store(config: Config | None) -> Store:
    return Store(config.store_path if config else Path.cwd() / DEFAULT_STORE)


def _parse_meta(pairs: list[str]) -> dict[str, str]:
    meta = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep:
            raise HookError(f"--meta expects KEY=VALUE, got {pair!r}")
        meta[key] = value
    return meta


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = _config(args)
        if args.command == "plugins":
            registry = build_registry(config)
            if args.action == "list":
                for name in registry.names():
                    spec = registry.get(name)
                    print(f"{name}\t{spec.source}\t{spec.description}".rstrip())
                return 0
            if config is None or "DEVTOOL_STORE" in os.environ:
                return registry.run(args.name, args.args)
            os.environ["DEVTOOL_STORE"] = str(config.store_path)  # visible to the plugin for this run only
            try:
                return registry.run(args.name, args.args)
            finally:
                del os.environ["DEVTOOL_STORE"]

        if args.command == "hooks":
            if config is None:
                raise HookError("hooks need a devtool.toml")
            result = run_hook(config, args.event, _parse_meta(args.meta))
            sys.stdout.write(result.stdout)
            sys.stderr.write(result.stderr)
            return result.returncode

        if args.command == "fixtures":
            rows = load_fixture(args.path)
            if args.into_store:
                with _store(config) as store:
                    for i, row in enumerate(rows):
                        store.add(args.path.stem, str(row.get("name", f"row-{i}")), row)
                print(f"loaded {len(rows)} records of kind {args.path.stem}")
            else:
                print(json.dumps(rows, indent=2, sort_keys=True))
            return 0

        with _store(config) as store:
            if args.command == "records":
                if args.action == "list":
                    for rec in store.list(args.kind):
                        print(f"{rec.id}\t{rec.kind}\t{rec.name}\t{rec.created_at}")
                elif args.action == "add":
                    payload = json.loads(args.payload)
                    if not isinstance(payload, dict):
                        raise ValueError("--payload must be a JSON object")
                    print(store.add(args.kind, args.name, payload))
                else:
                    if not store.delete(args.id):
                        print(f"no record {args.id}", file=sys.stderr)
                        return 1
                return 0
            removed = store.purge(args.kind, args.older_than)
            print(f"purged {removed} {args.kind} records older than {args.older_than} days")
            return 0
    except (ConfigError, PluginError, HookError, FixtureError, ValueError) as exc:
        print(f"devtool: error: {exc}", file=sys.stderr)
        return 1
