# Full default upstream Click baseline

6 December 2026. Owner: Khamir Desai.

Three fresh offline Docker containers at Click 8.5.1
`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` pass **2,434 cases each**, with zero failures,
zero flaky cases and 25 platform skips. Installing the missing `less` dependency restores
all 24 pager cases excluded by the earlier slim environment. The repository's own default
marker selection remains in force, including its deselected stress suite.

This is baseline engineering evidence, with no model inference. The original
`evidence/click/baseline.json` and all 2,410-P2P historical model cohorts are unchanged.
The final packages include the restored tests and have their own fresh Harbor controls.

To reproduce from a clean checkout, keep the new output separate:

```bash
make setup
make click
.venv/bin/gauntlet analyze --repo repos/click \
  --sha cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
  --runs 3 --out evidence/full-baseline-local --name click-full
```

`make setup` rebuilds the base image with `less`; the analyzer builds its repository layer.
The recorded run added `less` to the existing pristine repository image and ran the same
analyzer baseline mechanism three times as the unprivileged agent. The exact image identity,
restored node IDs and outcomes are retained in `summary.json`, `baseline.json` and the three
raw reports. Build-time dependency installation uses networking; test containers do not.
