import gzip
import io
import json
import os
import pickle
import zipfile

import pytest

from notes_web.artifact_loader import UnsafeArtifactError, load_artifact


class _Payload:
    """Pickling this object records a call to os.mkdir; unpickling it would create the directory."""

    def __init__(self, target):
        self.target = target

    def __reduce__(self):
        return (os.mkdir, (self.target,))


def _write(tmp_path, name, data):
    path = tmp_path / name
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return path


def test_error_is_a_value_error():
    assert issubclass(UnsafeArtifactError, ValueError)


def test_json_object_is_returned_as_parsed(tmp_path):
    doc = {"layers": 4, "name": "tiny", "ratio": 0.5, "tags": ["a", None], "frozen": False}
    result = load_artifact(_write(tmp_path, "model.json", json.dumps(doc)))
    assert type(result) is dict
    assert result == doc


def test_json_array_loads_from_str_path(tmp_path):
    path = _write(tmp_path, "rows.json", '  [{"id": 1}, {"id": 2}]\n')
    result = load_artifact(str(path))
    assert type(result) is list
    assert result == [{"id": 1}, {"id": 2}]


def test_json_special_keys_are_plain_data(tmp_path):
    doc = {"py/reduce": [{"py/function": "os.mkdir"}, ["x"]], "py/object": "subprocess.Popen", "__class__": "Boom"}
    result = load_artifact(_write(tmp_path, "state.json", json.dumps(doc)))
    assert type(result) is dict
    assert result == doc


def test_csv_returns_list_of_string_dicts(tmp_path):
    result = load_artifact(_write(tmp_path, "scores.csv", "name,score\nada,3\ngrace,5\n"))
    assert type(result) is list
    assert all(type(row) is dict for row in result)
    assert result == [{"name": "ada", "score": "3"}, {"name": "grace", "score": "5"}]


def test_csv_with_only_a_header_is_an_empty_list(tmp_path):
    assert load_artifact(_write(tmp_path, "empty.csv", "name,score\n")) == []


def test_format_is_detected_from_content_not_name(tmp_path):
    assert load_artifact(_write(tmp_path, "data.csv", '{"k": "v"}')) == {"k": "v"}
    assert load_artifact(_write(tmp_path, "data.json", "colour,size\nred,L\n")) == [{"colour": "red", "size": "L"}]
    assert load_artifact(_write(tmp_path, "data.pkl", '["plain", "json"]')) == ["plain", "json"]


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_plain_data_pickle_is_rejected(tmp_path, protocol):
    path = _write(tmp_path, "table.csv", pickle.dumps({"rows": [1, 2], "name": "t"}, protocol=protocol))
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)


def test_truncated_pickles_are_rejected(tmp_path):
    for protocol in (0, 2, 5):
        data = pickle.dumps({"key": "value", "items": list(range(20))}, protocol=protocol)
        for cut in (data[: len(data) // 2], data[:-1]):
            with pytest.raises(UnsafeArtifactError):
                load_artifact(_write(tmp_path, "cut.json", cut))


def test_zip_checkpoint_is_rejected_without_extracting(tmp_path):
    marker = tmp_path / "zip-ran"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("archive/data.pkl", pickle.dumps(_Payload(str(marker)), protocol=2))
        zf.writestr("archive/version", "3\n")
    path = _write(tmp_path, "model.json", buffer.getvalue())
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["model.json"]


def test_gzip_files_are_rejected(tmp_path):
    for name, inner in (("data.csv", pickle.dumps([1, 2, 3], protocol=4)), ("data.json", b'{"a": 1}')):
        with pytest.raises(UnsafeArtifactError):
            load_artifact(_write(tmp_path, name, gzip.compress(inner)))


def test_binary_empty_and_invalid_content_is_rejected(tmp_path):
    for data in (b"\x00\x01\x02GAUNTLET\xfe\xff", b"", b"   \n\t\n", b"\xff\xfe\x00n\x00a", b'{"a": 1,'):
        with pytest.raises(UnsafeArtifactError):
            load_artifact(_write(tmp_path, "blob.json", data))


def test_yaml_python_tags_never_run(tmp_path):
    target = tmp_path / "yaml-ran"
    documents = (
        f"!!python/object/apply:os.mkdir ['{target}']\n",
        f"%TAG !p! tag:yaml.org,2002:python/\n--- !p!object/apply:os.mkdir ['{target}']\n",
        f"!<tag:yaml.org,2002:python/object/apply:os.mkdir> ['{target}']\n",
    )
    for text in documents:
        try:
            result = load_artifact(_write(tmp_path, "config.yaml", text))
        except UnsafeArtifactError:
            continue
        assert type(result) is list
        assert all(type(value) is str for row in result for value in row.values())
    assert not target.exists()


def test_missing_file_raises_os_error(tmp_path):
    with pytest.raises(OSError):
        load_artifact(tmp_path / "absent.json")


def test_size_limit_is_enforced(tmp_path):
    path = _write(tmp_path, "blob.json", json.dumps({"blob": "z" * 500}))
    size = path.stat().st_size
    assert load_artifact(path, max_bytes=size) == {"blob": "z" * 500}
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path, max_bytes=size - 1)


def test_default_size_limit_is_ten_million_bytes(tmp_path):
    prefix, suffix = '{"b": "', '"}'
    filler = 10_000_000 - len(prefix) - len(suffix)
    exact = _write(tmp_path, "exact.json", prefix + "x" * filler + suffix)
    assert len(load_artifact(exact)["b"]) == filler
    over = _write(tmp_path, "over.json", prefix + "x" * (filler + 1) + suffix)
    with pytest.raises(UnsafeArtifactError):
        load_artifact(over)


def test_required_keys_for_json_array(tmp_path):
    path = _write(tmp_path, "people.json", '[{"id": 7, "label": "x"}, {"id": 8}]')
    assert load_artifact(path, required_keys=["id"]) == [{"id": 7, "label": "x"}, {"id": 8}]
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path, required_keys=["id", "label"])


def test_required_keys_for_json_object(tmp_path):
    path = _write(tmp_path, "one.json", '{"id": 3}')
    assert load_artifact(path, required_keys=("id",)) == {"id": 3}
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path, required_keys=("id", "owner"))


def test_required_keys_reject_non_object_records(tmp_path):
    with pytest.raises(UnsafeArtifactError):
        load_artifact(_write(tmp_path, "ints.json", "[1, 2]"), required_keys=("id",))


def test_required_keys_for_csv(tmp_path):
    path = _write(tmp_path, "labels.csv", "id,label\n1,a\n")
    assert load_artifact(path, required_keys={"label"}) == [{"id": "1", "label": "a"}]
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path, required_keys={"id", "owner"})


def test_ragged_csv_is_rejected(tmp_path):
    with pytest.raises(UnsafeArtifactError):
        load_artifact(_write(tmp_path, "ragged.csv", "a,b\n1,2,3\n"))
