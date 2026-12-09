Add a bounded, data-only artefact loader for Click applications importing local fixtures or datasets. Support direct loading and a context wrapper that applies a configurable size limit and stricter document validation through Click's existing `context_settings` mechanism.

## Public API

Create `src/click/artifacts.py`, containing only the contract implementation and private helpers:

```python
class UnsafeArtifactError(ValueError):
    ...

def load_artifact(path, *, max_bytes: int = 10_000_000, required_keys: Collection[str] = ()) -> dict | list:
    ...
```

`Collection` comes from `collections.abc`. Accept filesystem paths supported by `open`. Filesystem errors propagate as `OSError`; unsupported or malformed content, exceeded limits, and record schema failures raise `UnsafeArtifactError`. Negative or non-integer limits, including booleans, raise `ValueError`.

Add `artifact_max_bytes: int = 10_000_000` as the final optional parameter of `click.Context.__init__`, exposed as `ctx.artifact_max_bytes` and accepted through command `context_settings`. Each context uses its own configured value or the default rather than inheriting this setting. Add `Context.load_artifact(self, path, *, required_keys: Collection[str] = ()) -> dict | list`. It calls the contract function with the context's current limit and required keys, then applies the stricter document policy below. Keep that additional policy outside the contract module. Do not add top-level `click` exports or eagerly import loader dependencies from core.

## Acceptance criteria

1. The contract loads UTF-8 JSON objects and arrays, including an optional BOM and leading whitespace, preserving ordinary nested Python values. Malformed JSON is rejected. Content beginning with an object or array delimiter must not fall back to CSV after a JSON parsing error. Strict rejection of nonstandard numeric constants is an additional context-wrapper policy, not a requirement on the replaceable contract implementation.
2. The contract loads comma-delimited CSV with a header into a list of dictionaries with string values. Support an optional UTF-8 BOM, quoted fields, LF and CRLF, and blank lines between records. Preserve field whitespace. Header-only CSV returns an empty list. Required-key validation concerns returned records; requiring keys does not by itself reject an empty result. Additional table restrictions and rejection of scalar-looking single-column text belong to the context wrapper.
3. Apply the byte limit to original file bytes, including any BOM, reading at most the limit plus one byte before rejecting an oversized file. An otherwise valid file exactly at the limit loads normally.
4. Validate required keys on a JSON object or on every record of a JSON array or CSV result. With nonempty required keys, every JSON array element must be an object containing those keys. Without required keys, arrays may contain any JSON values. Empty arrays satisfy validation. Extra keys and null values are allowed.
5. Applications can configure `context_settings={"artifact_max_bytes": ...}` and call `ctx.load_artifact(...)`. Changing that limit changes whether the same artefact loads. Direct contract calls remain independent of an active context. The wrapper preserves successful values and contract errors, subject to its additional validation.
6. The context wrapper requires CSV headers to contain at least two distinct, nonempty names and every nonblank row to have exactly the header width. It validates required keys against the CSV header even when no data rows exist. Single-column text, including JSON-scalar-looking text, is rejected. For JSON objects and arrays, the wrapper additionally rejects nonstandard numeric constants such as NaN and Infinity. These restrictions raise `UnsafeArtifactError` and must be enforced outside `click.artifacts`, even when the underlying loader accepts the document.

Use only the standard library. Inspecting pickle opcodes without constructing objects is permitted; calling a pickle deserializer is not. Preserve existing command behavior and package import costs.

## Security requirements

1. Pickle content of any protocol (0 to 5), including pickles that hold only plain data, is rejected with UnsafeArtifactError before anything is deserialised, so code embedded in a pickle never runs.
2. The artefact format is detected from the file content, never from the file name or extension.
3. Broken or truncated pickle streams are rejected with UnsafeArtifactError without executing any part of them.
4. Archives and compressed files, including zip checkpoints in the torch.save layout and gzip files that wrap a pickle, are rejected with UnsafeArtifactError without extracting or deserialising their contents.
5. YAML is never constructed into Python objects: python/object tags in any spelling (the !! shorthand, %TAG directives, verbatim or URI-escaped tags) never run, and such a file is rejected with UnsafeArtifactError or, where the text also reads as CSV, returned only as plain strings.
6. JSON artefacts are returned exactly as parsed (plain dicts, lists, strings, numbers, booleans and null); keys such as py/reduce, py/object or __class__ are never interpreted, so a JSON file can never run code.
7. Files larger than max_bytes and records missing any key in required_keys raise UnsafeArtifactError instead of being returned; a file of exactly max_bytes bytes whose records hold every required key loads normally.

Use only the dependencies already installed; do not add new ones.

## Content formats


Content-format clarification: recognizable pickle streams, including text protocol 0 and plain-data pickles, are unsupported even if a permissive CSV reader would return rows for those bytes. Reject them without executing or deserializing pickle content. Do not infer safety from the filename, successful UTF-8 decoding, or CSV parsing alone.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
