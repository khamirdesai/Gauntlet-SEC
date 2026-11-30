# devtool-cli

A small project-automation CLI configured by `devtool.toml` (standard library only).

- **Plugins**: declared in `[plugins]` or installed under the `devtool.plugins` entry-point group.
- **Hooks**: commands per event in `[hooks]`, run without a shell; metadata arrives as `DEVTOOL_META_*` variables.
- **Fixtures**: load JSON or CSV fixture files, optionally into the record store.
- **Record store**: a local SQLite database of records, with `records` and `purge` commands.

```bash
pip install -e '.[test]'
devtool --config examples/devtool.toml plugins list
devtool --config examples/devtool.toml hooks run pre-release --meta version=1.2.0
devtool --config examples/devtool.toml purge --kind build --older-than 30
pytest -q
```

This repository is a practice target for Gauntlet-SEC; it is a normal tool, not a vulnerable lab.
