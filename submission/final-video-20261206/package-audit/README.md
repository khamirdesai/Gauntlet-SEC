# Submission evidence audit

Structural and hash audit of selected packages and recorded evidence; no fresh execution or model benchmark.

Status: **PASS**. Owner: Khamir Desai. Selected tasks: 9.

Recorded nop/oracle evidence was checked against verifier JSON and package test counts. This command
does not build images, rerun tests, validate current model access, or produce new benchmark observations.

Package SHA256 values cover relative file paths, contents and executable bits; referenced proof files
also receive SHA256 hashes. Supply `fingerprints.json` with `--against` to detect later drift. Hashes capture this audit's
inputs; historical execution evidence is not retroactively bound to newly recorded whole-package hashes.

| Package | Instruction revision | Nop | Oracle | Recorded proof | Gates | SHA256 |
|---|---:|---:|---:|---|---|---|
| [t01a-click](../../../tasks_out/click/t01a-click) | 1 | 0.0 | 1.0 | [nop JSON](../../../evidence/package/click/nop/t01a-click/results.json), [oracle JSON](../../../evidence/package/click/oracle/t01a-click/results.json) | [G1–G8](../../../evidence/t01a-click/gates.json) | `a7683679e2d50e8f46384fc5e325f0cb5ca25a8c3e8cf1d5f92dc83b946fe039` |
| [t02a-click](../../../tasks_out/click/t02a-click) | 1 | 0.0 | 1.0 | [nop JSON](../../../evidence/package/click/nop/t02a-click/results.json), [oracle JSON](../../../evidence/package/click/oracle/t02a-click/results.json) | [G1–G8](../../../evidence/t02a-click/gates.json) | `1bfbdeb6da6a7c220159025d96c3a0b29f351d5089a7e81c13a146bcd7e79cc0` |
| [t03a-click](../../../tasks_out/click/t03a-click) | 1 | 0.0 | 1.0 | [nop JSON](../../../evidence/package/click/nop/t03a-click/results.json), [oracle JSON](../../../evidence/package/click/oracle/t03a-click/results.json) | [G1–G8](../../../evidence/t03a-click/gates.json) | `899df3eb8307daf999fbc17dfd749a357492170bf2c8b5cb1f360a24cc4db31d` |
| [t04a-click](../../../tasks_out/click/t04a-click) | 1 | 0.0 | 1.0 | [nop JSON](../../../evidence/package/click/nop/t04a-click/results.json), [oracle JSON](../../../evidence/package/click/oracle/t04a-click/results.json) | [G1–G8](../../../evidence/t04a-click/gates.json) | `8ce24fc1e4d0a1c9567599db539fd7401a4f8f0c08e7481dfe95dc0ca1b0c803` |
| [t05a-click](../../../tasks_out/click/t05a-click) | 1 | 0.0 | 1.0 | [nop JSON](../../../evidence/package/click/nop/t05a-click/results.json), [oracle JSON](../../../evidence/package/click/oracle/t05a-click/results.json) | [G1–G8](../../../evidence/t05a-click/gates.json) | `cafd1767abf8bd8e8a6a863db71340b195b067b5b3ecaafd2940f8729e3cae7d` |
| [t06b-click](../../../tasks_out/click/t06b-click) | 1 | 0.0 | 1.0 | [nop JSON](../../../evidence/package/click/nop/t06b-click/results.json), [oracle JSON](../../../evidence/package/click/oracle/t06b-click/results.json) | [G1–G8](../../../evidence/t06b-click/gates.json) | `6a1cdc8bc2c8259608da70934d37aeb23428dfc6f51754be9794be2292cf5db9` |
| [t07a-click](../../../tasks_out/click/t07a-click) | 1 | 0.0 | 1.0 | [nop JSON](../../../evidence/package/click/nop/t07a-click/results.json), [oracle JSON](../../../evidence/package/click/oracle/t07a-click/results.json) | [G1–G8](../../../evidence/t07a-click/gates.json) | `48742d7095b3d9e004e9cea7b5e85fd57875af6a3ce496355e4611f491c8ba6f` |
| [t08a-click](../../../tasks_out/click/t08a-click) | 1 | 0.0 | 1.0 | [nop JSON](../../../evidence/package/click/nop/t08a-click/results.json), [oracle JSON](../../../evidence/package/click/oracle/t08a-click/results.json) | [G1–G8](../../../evidence/t08a-click/gates.json) | `0f40ed5d6929d0044a780366116663ad8e66043b47fe53518d20961a8aab856d` |
| [t09a-click-v2](../../../tasks_out/revisions/t09a-click-v2) | 2 | 0.0 | 1.0 | [nop JSON](../../../evidence/package/t09-revision/nop/results.json), [oracle JSON](../../../evidence/package/t09-revision/oracle/results.json) | [G1–G8](../../../evidence/t09a-click/gates.json) | `c9f535bfdda3226d8936ca9bd125d76788fb310209df7bbe135571f362afcc05` |

T09 revision 2 retains historical gates and unchanged tests/reference/environment; its recorded
nop/oracle proof uses the revised prompt. It is one feature, not an additional tenth task.

Variation: [divergence report](../../../evidence/variation/divergence.md). This proves library variation; the Click dataset has one variant per template.
