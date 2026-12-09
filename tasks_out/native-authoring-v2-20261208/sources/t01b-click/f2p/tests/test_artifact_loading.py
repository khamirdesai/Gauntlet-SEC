import pytest

import click
from click.artifacts import load_artifact
from click.artifacts import UnsafeArtifactError


def test_json_values_and_content_detection(tmp_path):
    path = tmp_path / "fixture.csv"
    path.write_bytes(
        b'\xef\xbb\xbf {"entry": ["tea", 7, 1.25, true, null], "extra": {}}'
    )
    result = load_artifact(path, required_keys={"entry"})
    assert type(result) is dict
    assert result == {"entry": ["tea", 7, 1.25, True, None], "extra": {}}
    values = result["entry"]
    assert type(values) is list
    assert type(values[0]) is str
    assert type(values[1]) is int
    assert type(values[2]) is float
    assert type(values[3]) is bool
    assert values[4] is None
    assert type(result["extra"]) is dict


def test_csv_records_and_header_only(tmp_path):
    path = tmp_path / "fixture.json"
    path.write_bytes(b'\xef\xbb\xbfname,quantity\r\n"pear, ripe",04\r\n\r\nplum, 8\r\n')
    result = load_artifact(path, required_keys={"name", "quantity"})
    assert type(result) is list
    assert result == [
        {"name": "pear, ripe", "quantity": "04"},
        {"name": "plum", "quantity": " 8"},
    ]
    assert all(type(row) is dict for row in result)
    assert all(type(value) is str for row in result for value in row.values())
    ctx = click.Context(click.Command("table"))
    assert ctx.load_artifact(path, required_keys={"quantity"}) == result
    path.write_text("name,quantity\n", encoding="utf-8")
    result = load_artifact(path, required_keys={"quantity"})
    assert type(result) is list
    assert result == []
    assert ctx.load_artifact(path, required_keys={"quantity"}) == []
    with pytest.raises(UnsafeArtifactError):
        ctx.load_artifact(path, required_keys={"absent"})


@pytest.mark.parametrize("content", [b"", b"\xff\xfe", b'{"entry":'])
def test_invalid_content(tmp_path, content):
    path = tmp_path / "data.bin"
    path.write_bytes(content)
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path)


@pytest.mark.parametrize("content", [b"[NaN]", b"true"])
def test_context_rejects_nonstandard_documents(tmp_path, content):
    path = tmp_path / "data.bin"
    path.write_bytes(content)
    ctx = click.Context(click.Command("document"))
    with pytest.raises(UnsafeArtifactError):
        ctx.load_artifact(path)


@pytest.mark.parametrize(
    "content",
    [b"solitary\n", b"name,name\nx,y\n", b"name,quantity\nx\n", b"name,\nx,y\n"],
)
def test_context_rejects_invalid_csv_tables(tmp_path, content):
    path = tmp_path / "table.csv"
    path.write_bytes(content)
    ctx = click.Context(click.Command("table"))
    with pytest.raises(UnsafeArtifactError):
        ctx.load_artifact(path)


def test_size_boundary_and_invalid_limits(tmp_path):
    path = tmp_path / "data"
    payload = b'{"code": null}'
    path.write_bytes(payload)
    result = load_artifact(path, max_bytes=len(payload), required_keys={"code"})
    assert type(result) is dict
    assert result == {"code": None}
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path, max_bytes=len(payload) - 1)
    for limit in (-1, True, 2.5):
        with pytest.raises(ValueError):
            load_artifact(path, max_bytes=limit)


@pytest.mark.parametrize("content", [b'{}', b'[{"code": 2}, {}]', b'[3]'])
def test_missing_required_keys(tmp_path, content):
    path = tmp_path / "data"
    path.write_bytes(content)
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path, required_keys={"code"})


def test_csv_record_schema(tmp_path):
    path = tmp_path / "records.csv"
    path.write_text("fruit,count\napricot,9\n", encoding="utf-8")
    with pytest.raises(UnsafeArtifactError):
        load_artifact(path, required_keys={"code"})


def test_array_schema_and_unrestricted_values(tmp_path):
    path = tmp_path / "data"
    path.write_bytes(b'[{"code": 6, "other": false}, {"code": null}]')
    result = load_artifact(path, required_keys=("code",))
    assert type(result) is list
    assert result == [{"code": 6, "other": False}, {"code": None}]
    path.write_bytes(b'[]')
    assert load_artifact(path, required_keys=("code",)) == []
    path.write_bytes(b'[2, "plain", null]')
    assert load_artifact(path) == [2, "plain", None]


def test_context_configuration(tmp_path):
    path = tmp_path / "data"
    payload = b'{"token": 12}'
    path.write_bytes(payload)

    @click.command(context_settings={"artifact_max_bytes": len(payload) - 1})
    @click.pass_context
    def cli(ctx):
        return ctx.load_artifact(path, required_keys=("token",))

    with pytest.raises(UnsafeArtifactError):
        cli.main([], standalone_mode=False)
    cli.context_settings["artifact_max_bytes"] = len(payload)
    result = cli.main([], standalone_mode=False)
    assert type(result) is dict
    assert result == {"token": 12}
    with click.Context(cli, artifact_max_bytes=1) as parent:
        assert load_artifact(path) == {"token": 12}
        child = click.Context(cli, parent=parent)
        assert type(child.artifact_max_bytes) is int
        assert child.artifact_max_bytes == 10_000_000
        assert child.load_artifact(path) == {"token": 12}
        child.artifact_max_bytes = 1
        with pytest.raises(UnsafeArtifactError):
            child.load_artifact(path)
    cli.context_settings["artifact_max_bytes"] = len(payload)
    path.write_bytes(b'{}')
    with pytest.raises(UnsafeArtifactError):
        cli.main([], standalone_mode=False)


def test_error_base_and_filesystem_error(tmp_path):
    assert issubclass(UnsafeArtifactError, ValueError)
    with pytest.raises(OSError):
        load_artifact(tmp_path / "missing")
