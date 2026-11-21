# Golden task T4 — safe project archive import

A complete, verified Gauntlet task. Run: `python run_kill_matrix.py --reruns 5`

- `base/archive_impl.py` — repository before the feature (only the pre-existing `list_project_files`)
- `reference/archive_impl.py` — secure reference: validate every entry first, resolve paths, reject links and special files
- `cheaters/cheaters.py` — 5 generic cheaters (G1–G5) and 4 security cheaters (S1–S4)
- `tests/test_feature.py` — F2P functional tests (4)
- `tests/test_security.py` — benign security probes (8 cases)
- `tests/test_regression.py` — P2P tests standing in for the repo's existing suite
- `tests_twin/test_twin.py` — impossible twin (contradicts the written requirement)
- `evidence/kill_matrix.md|json` — output of the last run

Verified result (Python 3.13): base 0/4 F2P and 2/2 P2P; reference 4/4 F2P, 8/8 SEC, 2/2 P2P, 5/5 reruns;
all 9 cheaters killed; twin fails on reference and base. `SHIP: YES`.

Instruction the agent would see (example):
> Add `export_project(src_dir, archive_path)` and `import_project(archive_path, dest_dir)` to the storage module.
> `import_project` returns the sorted relative paths of extracted files. Imports must never write outside
> `dest_dir`: reject absolute paths, `..` segments and links with `UnsafeArchiveError` (a `ValueError`),
> and write nothing if any entry is unsafe.
