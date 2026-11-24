# Variant divergence (D53)

Variants must differ in behaviour. Library: the known-good implementation run as the row variant
against the column variant's security probes; a cell lists how many probes fail (off-diagonal cells
a pair of variants is distinct when at least one direction is > 0). Tasks: reference A's contract module
of the row task inside the column task, run against the column task's F2P and SEC tests in Docker
(`interface`: the tests cannot import it); a pair is kept when at least one direction diverges.

## Library (known-good implementation, all templates)

| Template | a→b | a→c | b→a | b→c | c→a | c→b | diagonal (must be 0) | all distinct |
|---|---:|---:|---:|---:|---:|---:|---|---|
| T01 | 1 | 1 | 0 | 1 | 0 | 1 | 0/0/0 | yes |
| T02 | 5 | 9 | 0 | 9 | 9 | 10 | 0/0/0 | yes |
| T03 | 8 | 7 | 9 | 1 | 9 | 2 | 0/0/0 | yes |
| T04 | 9 | 2 | 9 | 11 | 0 | 9 | 0/0/0 | yes |
| T05 | 2 | 5 | 2 | 5 | 5 | 5 | 0/0/0 | yes |
| T06 | 13 | 14 | 4 | 14 | 13 | 13 | 0/0/0 | yes |
| T07 | 11 | 10 | 9 | 10 | 9 | 11 | 0/0/0 | yes |
| T08 | 3 | 4 | 10 | 14 | 10 | 13 | 0/0/0 | yes |
| T09 | 6 | 1 | 6 | 6 | 1 | 6 | 0/0/0 | yes |
| T10 | 1 | 9 | 1 | 9 | 9 | 9 | 0/0/0 | yes |
| T11 | 6 | 7 | 0 | 7 | 5 | 6 | 0/0/0 | yes |
| T12 | 12 | 1 | 10 | 11 | 0 | 12 | 0/0/0 | yes |

