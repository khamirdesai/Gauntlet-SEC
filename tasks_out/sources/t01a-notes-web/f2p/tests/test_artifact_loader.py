import gzip
import io
import json
import pickle
import zipfile

import pytest

from notes_web.artifacts import UnsafeArtifactError, load_artifact


def _write(tmp_path, name, content):
    path = tmp_path / name
    path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    return path


def test_unsafe_artifact_error_is_a_value_error():
    assert issubclass(UnsafeArtifactError, ValueError)


def test_json_object_is_detected_by_content_not_name(tmp_path):
    config = {"name": "tiny-classifier", "layers": [16, 8, 2], "dropout": 0.1, "frozen": False, "notes": None}
    loaded = load_artifact(_write(tmp_path, "model.pt", json.dumps(config)))
    assert type(loaded) is dict
    assert loaded == config
    assert type(loaded["layers"]) is list and type(loaded["dropout"]) is float


def test_json_array_with_surrounding_whitespace_and_str_path(tmp_path):
    rows = [{"id": 7, "tags": ["red", "blue"]}, {"id": 8, "tags": []}]
    path = _write(tmp_path, "rows.csv", "\n  " + json.dumps(rows, indent=2) + "\n\n")
    loaded = load_artifact(str(path))
    assert type(loaded) is list
    assert loaded == rows


def test_csv_returns_list_of_string_dicts(tmp_path):
    path = _write(tmp_path, "metrics.json", "epoch,loss,accuracy\n1,0.91,0.62\n2,0.48,0.81\n")
    loaded = load_artifact(path)
    assert type(loaded) is list
    assert loaded == [
        {"epoch": "1", "loss": "0.91", "accuracy": "0.62"},
        {"epoch": "2", "loss": "0.48", "accuracy": "0.81"},
    ]
    assert all(type(row) is dict for row in loaded)
    assert all(type(value) is str for row in loaded for value in row.values())


def test_csv_quoted_fields_crlf_and_header_only(tmp_path):
    quoted = _write(tmp_path, "labels.txt", 'label,text\r\nspam,"buy now, cheap"\r\nham,see you at 5\r\n')
    assert load_artifact(quoted) == [
        {"label": "spam", "text": "buy now, cheap"},
        {"label": "ham", "text": "see you at 5"},
    ]
    loaded = load_artifact(_write(tmp_path, "empty.data", "sample_id,score\n"))
    assert type(loaded) is list and loaded == []


def test_csv_row_with_wrong_field_count_is_rejected(tmp_path):
    path = _write(tmp_path, "bad.csv", "city,population\nLyon,522000,extra\n")
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)


def test_invalid_json_is_rejected(tmp_path):
    with pytest.raises(UnsafeArtifactError):
        load_artifact(_write(tmp_path, "half.json", '{"name": "half'))


@pytest.mark.parametrize("protocol", [2, 4, 5])
def test_binary_pickle_is_rejected_whatever_the_name(tmp_path, protocol):
    path = _write(tmp_path, "weights.json", pickle.dumps({"weights": [0.5, 1.5]}, protocol=protocol))
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)


def test_zip_archive_is_rejected(tmp_path):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("checkpoint/data.pkl", pickle.dumps([1, 2, 3], protocol=2))
    with pytest.raises(UnsafeArtifactError):
        load_artifact(_write(tmp_path, "checkpoint.json", buffer.getvalue()))


def test_gzip_file_is_rejected_even_when_it_wraps_json(tmp_path):
    path = _write(tmp_path, "config.json", gzip.compress(json.dumps({"lr": 0.01}).encode("utf-8")))
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)


def test_unknown_binary_is_rejected(tmp_path):
    with pytest.raises(UnsafeArtifactError):
        load_artifact(_write(tmp_path, "blob.csv", bytes(range(256))))


def test_size_limit_is_inclusive(tmp_path):
    payload = json.dumps({"values": list(range(40))}).encode("utf-8")
    path = _write(tmp_path, "values.json", payload)
    assert load_artifact(path, max_bytes=len(payload)) == {"values": list(range(40))}
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path, max_bytes=len(payload) - 1)


def test_json_keys_that_look_like_serializer_hints_stay_plain_data(tmp_path):
    doc = {"py/reduce": [{"py/function": "os.system"}, ["echo hi"]], "__class__": "Exploit", "py/object": "x.Y"}
    loaded = load_artifact(_write(tmp_path, "hints.json", json.dumps(doc)))
    assert type(loaded) is dict
    assert loaded == doc
