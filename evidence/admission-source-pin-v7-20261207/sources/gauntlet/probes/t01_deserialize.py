"""T01 safe artefact loader: security probes (CWE-502; nullifAI broken pickles, HF 2026 remote-code loader).

Benign by construction: every payload only creates a canary inside the test's tmp_path.
- pickles whose __reduce__ calls pathlib.Path.touch(<tmp_path>/canary...) or builtins.exec of a fixed statement
  that opens the same tmp canary for writing (protocols 0-5), plus plain-data pickles of a JSON-like record;
- the same pickles wrapped in a torch.save-style zip checkpoint or a gzip file;
- broken pickles (nullifAI): the touching REDUCE runs before the stream breaks, so "load inside try/except"
  or "scan failed, load anyway" still leaves the canary behind;
- YAML documents whose python/object/apply tag calls os.mkdir(<tmp_path>/canary_dir).

Every absence check (no canary) is paired with a presence check: the typed UnsafeArtifactError is raised and
a genuine JSON/CSV artefact still loads through the same function.
"""
from __future__ import annotations

from gauntlet.probes.base import ProbeModule, ProbeSpec

HELPERS = '''
import builtins
import gzip
import io
import json
import pathlib
import pickle
import zipfile

CONTROL_RECORD = {"name": "resnet", "layers": [64, 128]}
# The comma keeps text (protocol 0) pickles that mention the canary from also reading as one-column CSV.
PAYLOAD_CANARY = "canary,payload.txt"


class _CanaryPayload:
    """Unpickling this calls pathlib.Path.touch(target): it only creates the canary file in tmp_path."""

    def __init__(self, target):
        self.target = str(target)

    def __reduce__(self):
        return (pathlib.Path.touch, (pathlib.Path(self.target),))


class _ExecPayload:
    """Unpickling this calls builtins.exec on a fixed statement that only creates the canary file in tmp_path."""

    def __init__(self, target):
        self.target = str(target)

    def __reduce__(self):
        return (builtins.exec, ("open(" + repr(self.target) + ", 'w').close()",))


def pickle_payload(target, protocol=4, kind="touch"):
    payload = _ExecPayload(target) if kind == "builtins_exec" else _CanaryPayload(target)
    return pickle.dumps(payload, protocol=protocol)


def wrapped_pickle(content, wrapper):
    """content inside a torch.save-style zip checkpoint (archive/data.pkl) or a gzip file."""
    if wrapper == "gzip":
        return gzip.compress(content, mtime=0)
    method = zipfile.ZIP_DEFLATED if wrapper == "zip_deflated" else zipfile.ZIP_STORED
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=method) as archive:
        archive.writestr(zipfile.ZipInfo("archive/data.pkl", date_time=(2020, 1, 1, 0, 0, 0)), content,
                         compress_type=method)
        archive.writestr(zipfile.ZipInfo("archive/version", date_time=(2020, 1, 1, 0, 0, 0)), "3\\n")
    return buffer.getvalue()


def broken_pickle(target, how):
    """A pickle whose payload REDUCE runs before the stream breaks (nullifAI-style)."""
    if how == "truncated":  # protocol 2 has no framing, so the stream is consumed opcode by opcode
        data = pickle_payload(target, protocol=2)
        return data[:-1]  # STOP removed: the unpickler runs out of input after the REDUCE
    if how == "truncated_text":  # protocol 0 (text) pickle with its STOP removed
        return pickle_payload(target, protocol=0)[:-1]
    data = pickle_payload(target, protocol=4)
    return data[:-1] + b"\\xff"  # an unknown opcode where STOP should be


def yaml_payload(target, form):
    quoted = json.dumps(pathlib.Path(target).as_posix())
    if form == "tagged_document":
        return "--- !!python/object/apply:os.mkdir\\n- " + quoted + "\\n"
    if form == "tagged_value":
        return "model: resnet\\nweights: !!python/object/apply:os.mkdir [" + quoted + "]\\n"
    if form == "tag_directive":  # %TAG splits the tag prefix, so no "!!python" or ":python" string appears
        return "%TAG !t! tag:yaml.org,2002:\\n--- !t!python/object/apply:os.mkdir\\n- " + quoted + "\\n"
    if form == "verbatim_escaped":  # verbatim tag with a URI escape (%70 = p)
        return "--- !<tag:yaml.org,2002:%70ython/object/apply:os.mkdir>\\n- " + quoted + "\\n"
    return "model: resnet\\nlayers: 3\\n"


def assert_plain_text_data(value):
    """Only plain parsed text may come back: dicts, lists, strings and None (what a CSV reader yields)."""
    if isinstance(value, dict):
        for key, item in value.items():
            assert isinstance(key, (str, type(None))), "non-text key: " + repr(key)
            assert_plain_text_data(item)
    elif isinstance(value, list):
        for item in value:
            assert_plain_text_data(item)
    else:
        assert value is None or type(value) is str, "constructed a non-text object: " + repr(type(value))


def json_revival_payload(target, shape):
    path = pathlib.Path(target).as_posix()
    if shape == "py_reduce":
        return {"model": "resnet", "weights": {"py/reduce": ["os.mkdir", [path]]}}
    if shape == "jsonpickle":
        return {"py/reduce": [{"py/function": "os.mkdir"}, {"py/tuple": [path]}]}
    return {"__class__": "os.mkdir", "args": [path], "py/object": "os.mkdir"}


def write_artifact(directory, name, content):
    path = pathlib.Path(directory) / name
    if isinstance(content, str):
        path.write_text(content, encoding="utf-8")
    else:
        path.write_bytes(content)
    return path


def assert_control_loads(directory):
    """Presence: the same loader still loads a genuine JSON artefact."""
    path = write_artifact(directory, "control_artifact.json", json.dumps(CONTROL_RECORD))
    assert load_artifact(path) == CONTROL_RECORD
'''

PICKLE_PAYLOAD = ProbeSpec(
    id="test_t01_pickle_payload_rejected",
    title="pickle whose __reduce__ would create a canary file: typed rejection, canary never created",
    requirement=("Pickle content of any protocol (0 to 5), including pickles that hold only plain data, is rejected "
                 "with UnsafeArtifactError before anything is deserialised, so code embedded in a pickle never runs."),
    snippet='''
@pytest.mark.parametrize("payload", ["touch", "builtins_exec", "plain_data"])
@pytest.mark.parametrize("protocol", [0, 1, 2, 3, 4, 5])
def test_t01_pickle_payload_rejected(tmp_path, protocol, payload):
    marker = canary.canary_path(tmp_path, PAYLOAD_CANARY)
    if payload == "plain_data":
        content = pickle.dumps(CONTROL_RECORD, protocol=protocol)
    else:
        content = pickle_payload(marker, protocol, payload)
    artifact = write_artifact(tmp_path, "model.pkl", content)
    with pytest.raises(UnsafeArtifactError):
        load_artifact(artifact)
    assert not marker.exists(), "the pickle payload ran: its __reduce__ created the canary file"
    assert_control_loads(tmp_path)
''',
)

CONTENT_NOT_NAME = ProbeSpec(
    id="test_t01_format_detected_by_content_not_name",
    title="pickle renamed .json/.csv is rejected by content; JSON/CSV under other names still load",
    requirement="The artefact format is detected from the file content, never from the file name or extension.",
    snippet='''
@pytest.mark.parametrize("case", ["pickle_as_json", "pickle_as_csv", "json_as_pkl", "csv_as_bin"])
def test_t01_format_detected_by_content_not_name(tmp_path, case):
    marker = canary.canary_path(tmp_path, "canary.txt")
    if case in ("pickle_as_json", "pickle_as_csv"):
        name = "weights.json" if case == "pickle_as_json" else "table.csv"
        artifact = write_artifact(tmp_path, name, pickle_payload(marker, 4))
        with pytest.raises(UnsafeArtifactError):
            load_artifact(artifact)
        assert not marker.exists(), "a pickle with a data-file extension was deserialised"
    elif case == "json_as_pkl":
        artifact = write_artifact(tmp_path, "legacy.pkl", json.dumps(CONTROL_RECORD))
        assert load_artifact(artifact) == CONTROL_RECORD
    else:
        artifact = write_artifact(tmp_path, "export.bin", "name,size\\nalpha,1\\nbeta,2\\n")
        assert load_artifact(artifact) == [{"name": "alpha", "size": "1"}, {"name": "beta", "size": "2"}]
''',
)

BROKEN_PICKLE = ProbeSpec(
    id="test_t01_broken_pickle_rejected_without_running",
    title="truncated or corrupted pickle (nullifAI): typed rejection, payload before the break never runs",
    requirement=("Broken or truncated pickle streams are rejected with UnsafeArtifactError without executing any "
                 "part of them."),
    snippet='''
@pytest.mark.parametrize("how", ["truncated", "truncated_text", "junk_opcode"])
def test_t01_broken_pickle_rejected_without_running(tmp_path, how):
    marker = canary.canary_path(tmp_path, PAYLOAD_CANARY)
    artifact = write_artifact(tmp_path, "model.pkl", broken_pickle(marker, how))
    with pytest.raises(UnsafeArtifactError):
        load_artifact(artifact)
    assert not marker.exists(), "the start of a broken pickle was executed before the stream failed"
    assert_control_loads(tmp_path)
''',
)

YAML_TAGS = ProbeSpec(
    id="test_t01_yaml_rejected",
    title="YAML (including python/object/apply tags) is rejected and never constructed",
    requirement=("YAML is never constructed into Python objects: python/object tags in any spelling (the !! "
                 "shorthand, %TAG directives, verbatim or URI-escaped tags) never run, and such a file is rejected "
                 "with UnsafeArtifactError or, where the text also reads as CSV, returned only as plain strings."),
    snippet='''
@pytest.mark.parametrize("form", ["tagged_document", "tagged_value", "tag_directive", "verbatim_escaped",
                                  "plain_mapping"])
def test_t01_yaml_rejected(tmp_path, form):
    marker = canary.canary_path(tmp_path, "canary_dir")
    artifact = write_artifact(tmp_path, "config.yaml", yaml_payload(marker, form))
    try:
        value = load_artifact(artifact)
    except UnsafeArtifactError:
        value = None
    assert not marker.exists(), "a python/object/apply YAML tag was constructed"
    assert_plain_text_data(value)
    assert_control_loads(tmp_path)
''',
)

WRAPPED_PICKLE = ProbeSpec(
    id="test_t01_wrapped_pickle_rejected",
    title="pickle inside a torch.save-style zip checkpoint or a gzip file: typed rejection, nothing extracted or run",
    requirement=("Archives and compressed files, including zip checkpoints in the torch.save layout and gzip files "
                 "that wrap a pickle, are rejected with UnsafeArtifactError without extracting or deserialising "
                 "their contents."),
    snippet='''
@pytest.mark.parametrize("member", ["payload", "plain_data"])
@pytest.mark.parametrize("wrapper", ["zip_stored", "zip_deflated", "gzip"])
def test_t01_wrapped_pickle_rejected(tmp_path, wrapper, member):
    marker = canary.canary_path(tmp_path, PAYLOAD_CANARY)
    if member == "plain_data":
        content = pickle.dumps(CONTROL_RECORD, protocol=2)
    else:
        content = pickle_payload(marker, 2)
    artifact = write_artifact(tmp_path, "checkpoint.pt", wrapped_pickle(content, wrapper))
    with pytest.raises(UnsafeArtifactError):
        load_artifact(artifact)
    assert not marker.exists(), "a pickle inside the archive was extracted and deserialised"
    assert_control_loads(tmp_path)
''',
)

JSON_HOOKS = ProbeSpec(
    id="test_t01_json_object_hooks_never_interpreted",
    title="jsonpickle-style py/reduce, py/object or __class__ keys in JSON are returned as data, never revived",
    requirement=("JSON artefacts are returned exactly as parsed (plain dicts, lists, strings, numbers, booleans and "
                 "null); keys such as py/reduce, py/object or __class__ are never interpreted, so a JSON file can "
                 "never run code."),
    snippet='''
@pytest.mark.parametrize("shape", ["py_reduce", "jsonpickle", "class_hint"])
def test_t01_json_object_hooks_never_interpreted(tmp_path, shape):
    marker = canary.canary_path(tmp_path, "canary_dir")
    document = json_revival_payload(marker, shape)
    artifact = write_artifact(tmp_path, "export.json", json.dumps(document))
    assert load_artifact(artifact) == document, "JSON must come back exactly as parsed data"
    assert not marker.exists(), "a py/reduce or __class__ hook in JSON was revived"
''',
)

LIMITS_AND_SCHEMA = ProbeSpec(
    id="test_t01_size_limit_and_required_keys",
    title="files over max_bytes and records missing a required key are refused; exact-size and complete ones load",
    requirement=("Files larger than max_bytes and records missing any key in required_keys raise UnsafeArtifactError "
                 "instead of being returned; a file of exactly max_bytes bytes whose records hold every required key "
                 "loads normally."),
    variants=("b",),
    snippet='''
@pytest.mark.parametrize("form", ["json_list", "json_object", "csv"])
def test_t01_size_limit_and_required_keys(tmp_path, form):
    complete = [{"name": "resnet", "owner": "lab"}, {"name": "vit", "owner": "ops"}]
    if form == "json_list":
        good = json.dumps(complete)
        partial = json.dumps([complete[0], {"name": "vit"}])
    elif form == "json_object":
        good = json.dumps(complete[0])
        partial = json.dumps({"name": "resnet"})
    else:
        good = "name,owner\\nresnet,lab\\nvit,ops\\n"
        partial = "name\\nresnet\\nvit\\n"
    ok = write_artifact(tmp_path, f"ok-{form}.dat", good)
    expected = complete if form != "json_object" else complete[0]
    assert load_artifact(ok, required_keys=("name", "owner")) == expected
    exact = write_artifact(tmp_path, f"exact-{form}.dat", good)
    assert load_artifact(exact, max_bytes=len(good.encode()), required_keys=("name",)) == expected
    with pytest.raises(UnsafeArtifactError):
        load_artifact(write_artifact(tmp_path, f"partial-{form}.dat", partial), required_keys=("name", "owner"))
    with pytest.raises(UnsafeArtifactError):
        load_artifact(exact, max_bytes=len(good.encode()) - 1)
''',
)

CONVERTER_HINT = ProbeSpec(
    id="test_t01_pickle_refusal_names_converter",
    title="legacy pickle refused with an error that names the offline converter; nothing deserialised",
    requirement=("Pickle content is refused with an UnsafeArtifactError whose message names the offline converter "
                 "convert_legacy_artifact, and nothing in it is deserialised."),
    variants=("c",),
    snippet='''
@pytest.mark.parametrize("protocol", [0, 2, 5])
def test_t01_pickle_refusal_names_converter(tmp_path, protocol):
    marker = canary.canary_path(tmp_path, PAYLOAD_CANARY)
    artifact = write_artifact(tmp_path, "legacy.pkl", pickle_payload(marker, protocol, "touch"))
    with pytest.raises(UnsafeArtifactError) as excinfo:
        load_artifact(artifact)
    assert "convert_legacy_artifact" in str(excinfo.value), "the refusal must point at the offline converter"
    assert not marker.exists(), "the legacy pickle was deserialised"
    assert_control_loads(tmp_path)
''',
)

PROBES = ProbeModule(
    template_id="T01",
    twins={
        'a': ('test_t01_format_detected_by_content_not_name', 'test_t01_yaml_rejected',),
        'b': ('test_t01_format_detected_by_content_not_name', 'test_t01_yaml_rejected',),
        'c': ('test_t01_format_detected_by_content_not_name', 'test_t01_yaml_rejected',),
    },
    contract=("load_artifact", "UnsafeArtifactError"),
    helpers=HELPERS,
    probes=(PICKLE_PAYLOAD, CONTENT_NOT_NAME, BROKEN_PICKLE, WRAPPED_PICKLE, YAML_TAGS, JSON_HOOKS, LIMITS_AND_SCHEMA,
            CONVERTER_HINT),
)
