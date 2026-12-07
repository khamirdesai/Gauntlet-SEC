# Variant divergence (D53)

Variants must differ in behaviour. Library: the known-good implementation run as the row variant
against the column variant's security probes; a cell lists how many probes fail (off-diagonal cells
a pair of variants is distinct when at least one direction is > 0). Tasks: reference A's contract module
of the row task inside the column task, run against the column task's F2P and SEC tests in Docker
(`interface`: the tests cannot import it); a pair is kept when at least one direction diverges.

## Tasks on click

No template shipped two variants on this repository.

