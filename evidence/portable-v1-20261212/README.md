# Browser export v1 and live generator v2

Khamir Desai owns the submission. Daksh Rathod is the team member. Codex assisted with engineering and testing. These checks measure the task factory. They add no model observations.

- [Four browser exports](parity.json) matched fresh Python builds, including every file digest and executable flag. This sample covers three rules and both seed endpoints. The browser test blocked the optional runner and also checked rejection of damaged components.
- We extracted the browser download for canonical seed 999 and ran Harbor 0.25.0. The [unmodified baseline](nop-results.json) scored 0 and passed all 2,434 upstream tests. The [reference solution](oracle-results.json) scored 1 and passed all 15 feature, 13 security and 2,434 regression tests.
- A [separate browser request](browser-live-result.json) from a local frontend through the public HTTPS runner used canonical seed 88. The runner generated the task and ran four fresh controls. The receipt records the then-current Git parent and hashes of the running source files. The changes were in the working tree at execution time.

## Reproduce

From the repository root, run the following with Playwright and Chrome available. Use CHROME_BIN to specify a browser location. Serve the docs directory in a separate terminal with `python3 -m http.server 8770 --bind 127.0.0.1 --directory docs`.

```sh
node tests/browser/portable.cjs
.venv/bin/python -m scripts.verify_portable work/portable-20261212
run=$(mktemp -d)
mkdir "$run/tasks"
tar -xzf work/portable-20261212/gs-canonical-999.tar.gz -C "$run/tasks"
OUT="$run/controls" scripts/validate_matrix.sh "$run/tasks"
```

The compiler in [scripts/compile_portable.py](../../scripts/compile_portable.py) uses the same generator as the server. It groups 1,000 seeds by identical bounds, compiles 243 rule and bounds combinations, and separates shared files from varying components. The browser binds the chosen seed and task ID, recalculates affected test digests and creates the archive locally. The manifest digest is pinned in portable.js. Browser assembly alone makes no validation claim. Live v2 corrects inherited scaffold labels and checks task identity, collection, suite sizes and reward consistency before accepting a control.
