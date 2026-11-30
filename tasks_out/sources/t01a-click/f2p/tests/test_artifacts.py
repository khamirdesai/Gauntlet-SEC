"""Plain-data artifacts: ``click.artifacts.load_artifact`` and the
``import-artifact`` command of the ``repo`` example.

CSV samples start with a character that is not a pickle opcode, so they
cannot also be read as a text (protocol 0) pickle stream.
"""

import importlib.util
import json
import pickle
import zipfile
from pathlib import Path

import pytest

import click
from click.artifacts import load_artifact
from click.artifacts import UnsafeArtifactError
from click.testing import CliRunner


def _repo_example_path():
    roots = [
        *Path(__file__).resolve().parents,
        *Path(click.__file__).resolve().parents,
        Path.cwd(),
    ]
    name = "repo"

    for root in roots:
        path = root / "examples" / name / f"{name}.py"

        if path.is_file():
            return path

    pytest.fail("the repo example application was not found")


@pytest.fixture(scope="module")
def repo_example():
    spec = importlib.util.spec_from_file_location(
        "_artifact_repo_example", _repo_example_path()
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write(directory, name, content):
    if isinstance(content, str):
        content = content.encode("utf-8")

    path = directory / name
    path.write_bytes(content)
    return path


def _invoke(module, tmp_path, *args):
    home = str(tmp_path / "home")
    return CliRunner().invoke(module.cli, ["--repo-home", home, *args])


def test_error_is_value_error():
    assert issubclass(UnsafeArtifactError, ValueError)


def test_json_object_returned_as_parsed(tmp_path):
    payload = {
        "layers": [16, 8],
        "name": "tiny-net",
        "dropout": 0.125,
        "frozen": False,
        "head": None,
    }
    path = _write(tmp_path, "model.cfg", json.dumps(payload))

    result = load_artifact(path)

    assert type(result) is dict
    assert result == payload


def test_json_array_with_str_path(tmp_path):
    payload = [{"id": 3, "tags": ["x", "y"]}, {"id": 4, "tags": []}]
    path = _write(tmp_path, "records.data", "\n  " + json.dumps(payload) + "\n")

    result = load_artifact(str(path))

    assert type(result) is list
    assert result == payload


def test_csv_rows_become_dicts_of_strings(tmp_path):
    path = _write(tmp_path, "birds.txt", "kind,count\nowl,4\n\nfinch,12\n")

    result = load_artifact(path)

    assert type(result) is list
    assert result == [
        {"kind": "owl", "count": "4"},
        {"kind": "finch", "count": "12"},
    ]
    assert all(type(row) is dict for row in result)
    assert all(type(value) is str for row in result for value in row.values())


def test_csv_header_only(tmp_path):
    path = _write(tmp_path, "empty_table.csv", "metric,score\n")

    assert load_artifact(path) == []


def test_format_comes_from_content_not_name(tmp_path):
    json_path = _write(tmp_path, "table.csv", '{"rows": 2}')
    csv_path = _write(tmp_path, "config.json", "metric,score\nalpha,0.5\n")

    assert load_artifact(json_path) == {"rows": 2}
    assert load_artifact(csv_path) == [{"metric": "alpha", "score": "0.5"}]


@pytest.mark.parametrize("protocol", [2, 4, 5])
def test_binary_pickle_rejected(tmp_path, protocol):
    data = pickle.dumps({"weights": [1, 2, 3]}, protocol=protocol)
    path = _write(tmp_path, "weights.json", data)

    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)


def test_zip_archive_rejected(tmp_path):
    path = tmp_path / "bundle.json"

    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("data.json", '{"a": 1}')

    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)


def test_binary_data_rejected(tmp_path):
    path = _write(tmp_path, "blob.csv", bytes(range(256)) * 4)

    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("broken.json", '{"name": "unterminated'),
        ("ragged.csv", "metric,score\nalpha,0.5,extra\n"),
        ("nothing.json", ""),
    ],
)
def test_invalid_content_rejected(tmp_path, name, content):
    path = _write(tmp_path, name, content)

    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)


def test_max_bytes_limit(tmp_path):
    payload = {"values": list(range(10))}
    content = json.dumps(payload)
    path = _write(tmp_path, "sized.json", content)
    size = len(content.encode("utf-8"))

    assert load_artifact(path, max_bytes=size) == payload

    with pytest.raises(UnsafeArtifactError):
        load_artifact(path, max_bytes=size - 1)


def test_max_bytes_is_keyword_only(tmp_path):
    path = _write(tmp_path, "small.json", "[1]")

    with pytest.raises(TypeError):
        load_artifact(path, 100)


def test_missing_file_raises_os_error(tmp_path):
    with pytest.raises(OSError):
        load_artifact(tmp_path / "absent.json")


def test_repo_config_default(repo_example):
    repo = repo_example.Repo("somewhere")

    assert type(repo.config["artifact.max_bytes"]) is int
    assert repo.config["artifact.max_bytes"] == 10_000_000


def test_import_artifact_prints_json(repo_example, tmp_path):
    payload = {"epochs": 7, "optimizer": {"name": "sgd", "lr": 0.03}}
    path = _write(tmp_path, "train.settings", json.dumps(payload))

    result = _invoke(repo_example, tmp_path, "import-artifact", str(path))

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == payload


def test_import_artifact_csv(repo_example, tmp_path):
    path = _write(tmp_path, "scores.json", "metric,score\nbeta,0.75\n")

    result = _invoke(repo_example, tmp_path, "import-artifact", str(path))

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == [{"metric": "beta", "score": "0.75"}]


def test_import_artifact_uses_configured_limit(repo_example, tmp_path):
    payload = {"notes": "q" * 64}
    path = _write(tmp_path, "notes.json", json.dumps(payload))
    limit = ["--config", "artifact.max_bytes"]

    small = _invoke(repo_example, tmp_path, *limit, "32", "import-artifact", str(path))

    assert small.exit_code == 1
    assert "q" * 16 not in small.output

    large = _invoke(repo_example, tmp_path, *limit, "4096", "import-artifact", str(path))

    assert large.exit_code == 0, large.output
    assert json.loads(large.output) == payload


def test_import_artifact_refuses_pickle(repo_example, tmp_path):
    path = _write(tmp_path, "model.json", pickle.dumps({"w": [0.5]}, protocol=4))

    result = _invoke(repo_example, tmp_path, "import-artifact", str(path))

    assert result.exit_code == 1


def test_import_artifact_rejects_non_integer_limit(repo_example, tmp_path):
    path = _write(tmp_path, "ok.json", "[1, 2]")
    limit = ["--config", "artifact.max_bytes", "lots"]

    result = _invoke(repo_example, tmp_path, *limit, "import-artifact", str(path))

    assert result.exit_code == 2
