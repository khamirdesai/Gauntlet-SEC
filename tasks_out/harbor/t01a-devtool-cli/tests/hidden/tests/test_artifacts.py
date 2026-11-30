import json
import pickle
import zipfile

import pytest

from devtool_cli.artifacts import UnsafeArtifactError, load_artifact


def test_error_class_is_value_error():
    assert issubclass(UnsafeArtifactError, ValueError)


def test_json_object_and_array_returned_as_parsed(tmp_path):
    record = {"layers": 3, "name": "tiny", "ratio": 0.25, "tags": ["a", None, True]}
    (tmp_path / "model.json").write_text(json.dumps(record))
    (tmp_path / "rows.json").write_text(json.dumps([{"x": 1.5}, {"x": 2}, "loose"]))
    obj = load_artifact(tmp_path / "model.json")
    assert type(obj) is dict
    assert obj == record
    arr = load_artifact(str(tmp_path / "rows.json"))
    assert type(arr) is list
    assert arr == [{"x": 1.5}, {"x": 2}, "loose"]


def test_json_special_keys_are_plain_data(tmp_path):
    payload = {"py/reduce": [{"py/type": "os.system"}, {"py/tuple": ["echo hi"]}], "__class__": "os._wrap_close"}
    (tmp_path / "state.json").write_text(json.dumps(payload))
    result = load_artifact(tmp_path / "state.json")
    assert type(result) is dict
    assert result == payload


def test_csv_rows_are_dicts_of_strings(tmp_path):
    (tmp_path / "scores.csv").write_text('player,score,note\nana,17,"first, best"\n\nbo,4,\n')
    rows = load_artifact(tmp_path / "scores.csv")
    assert type(rows) is list
    assert rows == [{"player": "ana", "score": "17", "note": "first, best"},
                    {"player": "bo", "score": "4", "note": ""}]
    assert all(type(row) is dict for row in rows)
    assert all(type(value) is str for row in rows for value in row.values())


def test_header_only_csv_gives_empty_list(tmp_path):
    (tmp_path / "empty.csv").write_text("alpha,beta\n")
    result = load_artifact(tmp_path / "empty.csv")
    assert type(result) is list
    assert result == []


def test_utf8_bom_is_ignored(tmp_path):
    (tmp_path / "excel.csv").write_bytes(bytes.fromhex("efbbbf") + "id,label\n7,seven\n".encode("utf-8"))
    assert load_artifact(tmp_path / "excel.csv") == [{"id": "7", "label": "seven"}]


def test_format_detected_from_content_not_name(tmp_path):
    (tmp_path / "data.csv").write_text('{"kind": "json"}')
    (tmp_path / "data.json").write_text("col_a,col_b\n1,2\n")
    (tmp_path / "artifact").write_text("[3, 1, 2]")
    assert load_artifact(tmp_path / "data.csv") == {"kind": "json"}
    assert load_artifact(tmp_path / "data.json") == [{"col_a": "1", "col_b": "2"}]
    assert load_artifact(tmp_path / "artifact") == [3, 1, 2]


def test_size_limit(tmp_path):
    body = json.dumps({"blob": "q" * 64})
    path = tmp_path / "blob.json"
    path.write_text(body)
    size = len(body.encode("utf-8"))
    assert load_artifact(path, max_bytes=size) == {"blob": "q" * 64}
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path, max_bytes=size - 1)


@pytest.mark.parametrize("protocol", [0, 2, 5])
def test_pickle_rejected_even_with_json_name(tmp_path, protocol):
    path = tmp_path / "params.json"
    path.write_bytes(pickle.dumps({"w": [1, 2]}, protocol=protocol))
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)


def test_zip_archive_rejected(tmp_path):
    path = tmp_path / "bundle.json"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("data.json", '{"inner": true}')
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)


@pytest.mark.parametrize("content", [
    b"",
    b"  \n\n",
    b"\x00\x01binary\xff\xfe",
    b'{"open": ',
    b"[1, 2",
    b"left,right\nonly-one\n",
    b"left,right\na,b,c\n",
    b",right\na,b\n",
    b"dup,dup\n1,2\n",
])
def test_unsupported_or_malformed_content_rejected(tmp_path, content):
    path = tmp_path / "input.dat"
    path.write_bytes(content)
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)


def test_missing_file_raises_os_error(tmp_path):
    with pytest.raises(OSError):
        load_artifact(tmp_path / "absent.json")
