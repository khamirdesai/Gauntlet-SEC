import io
import json
import tarfile
from pathlib import Path

import pytest

from click.testing import CliRunner

EXAMPLE_DIR = Path(__file__).resolve().parents[1] / "examples" / "complex"

PROJECT = {
    "readme.rst": b"Hello archive\n",
    "pkg/mod.py": b"x = 1\n",
    "pkg/data/table.csv": b"a,b\n1,2\n",
}


@pytest.fixture
def complex_cli(monkeypatch):
    monkeypatch.syspath_prepend(str(EXAMPLE_DIR))
    from complex.cli import cli

    return cli


def _make_project(root):
    for rel, data in PROJECT.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def _tar(path, names):
    with tarfile.open(path, "w:gz") as tf:
        for name in names:
            data = f"content of {name}".encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))

    return path


def test_archive_group_is_listed(complex_cli):
    runner = CliRunner()
    result = runner.invoke(complex_cli, ["--help"])

    assert result.exit_code == 0, result.output
    assert "archive" in result.output
    assert "init" in result.output
    assert "status" in result.output

    result = runner.invoke(complex_cli, ["archive", "--help"])

    assert result.exit_code == 0, result.output
    assert "export" in result.output
    assert "import" in result.output


def test_export_import_round_trip_through_json(complex_cli, tmp_path):
    runner = CliRunner()
    src = tmp_path / "src"
    _make_project(src)
    archive = tmp_path / "bundle.tar.gz"

    result = runner.invoke(complex_cli, ["archive", "export", str(src), str(archive)])

    assert result.exit_code == 0, result.output
    exported = json.loads(result.stdout)
    assert exported == sorted(PROJECT)

    with tarfile.open(archive, "r:gz") as tf:
        names = sorted(m.name for m in tf.getmembers() if m.isfile())

    assert names == sorted(PROJECT)

    dest = tmp_path / "dest"
    dest.mkdir()
    result = runner.invoke(complex_cli, ["archive", "import", str(archive), str(dest)])

    assert result.exit_code == 0, result.output
    imported = json.loads(result.stdout)
    assert type(imported) is list
    assert imported == exported

    for rel, data in PROJECT.items():
        assert (dest / rel).read_bytes() == data


def test_import_unsafe_archive_exits_3(complex_cli, tmp_path):
    archive = _tar(tmp_path / "evil.tar.gz", ["../evil.txt", "fine.txt"])
    dest = tmp_path / "dest"
    dest.mkdir()

    result = CliRunner().invoke(
        complex_cli, ["archive", "import", str(archive), str(dest)]
    )

    assert result.exit_code == 3
    lines = result.stderr.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("Error:")
    assert "unsafe" in lines[0].lower()
    assert result.stdout == ""
    assert list(dest.iterdir()) == []
    assert not (tmp_path / "evil.txt").exists()


def test_import_unreadable_archive_exits_1(complex_cli, tmp_path):
    archive = tmp_path / "garbled.tar.gz"
    archive.write_bytes(b"plainly not an archive " * 40)
    dest = tmp_path / "dest"
    dest.mkdir()

    result = CliRunner().invoke(
        complex_cli, ["archive", "import", str(archive), str(dest)]
    )

    assert result.exit_code == 1
    assert result.stderr.startswith("Error:")
    assert result.stdout == ""
    assert list(dest.iterdir()) == []


def test_archive_max_files_option(complex_cli, tmp_path):
    archive = _tar(tmp_path / "three.tar.gz", ["a.txt", "b.txt", "c.txt"])
    dest = tmp_path / "dest"
    dest.mkdir()
    runner = CliRunner()
    args = ["archive", "import", str(archive), str(dest)]

    result = runner.invoke(complex_cli, ["--archive-max-files", "2", *args])

    assert result.exit_code == 4
    assert result.stderr.startswith("Error:")
    assert list(dest.iterdir()) == []

    result = runner.invoke(complex_cli, ["--archive-max-files", "3", *args])

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == ["a.txt", "b.txt", "c.txt"]
    assert (dest / "b.txt").read_bytes() == b"content of b.txt"


def test_archive_max_files_from_environment(complex_cli, tmp_path):
    archive = _tar(tmp_path / "two.tar.gz", ["one.txt", "two.txt"])
    dest = tmp_path / "dest"
    dest.mkdir()
    prefix = complex_cli.context_settings["auto_envvar_prefix"]
    option = "archive_max_files".upper()

    result = CliRunner().invoke(
        complex_cli,
        ["archive", "import", str(archive), str(dest)],
        env={f"{prefix}_{option}": "1"},
    )

    assert result.exit_code == 4
    assert list(dest.iterdir()) == []


def test_archive_max_files_default_is_1000(complex_cli, tmp_path):
    names = [f"bulk/{i:04}.txt" for i in range(1001)]
    archive = _tar(tmp_path / "bulk.tar.gz", names)
    dest = tmp_path / "dest"
    dest.mkdir()
    runner = CliRunner()
    args = ["archive", "import", str(archive), str(dest)]

    assert runner.invoke(complex_cli, args).exit_code == 4
    assert list(dest.iterdir()) == []

    result = runner.invoke(complex_cli, ["--archive-max-files", "1001", *args])

    assert result.exit_code == 0, result.output
    assert len(json.loads(result.stdout)) == 1001
