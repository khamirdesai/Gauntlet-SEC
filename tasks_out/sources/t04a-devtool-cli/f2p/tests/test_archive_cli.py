import io
import tarfile

import pytest

from devtool_cli.cli import main
from devtool_cli.config import ConfigError, load_config
from devtool_cli.store import Store


@pytest.fixture
def run(project, monkeypatch):
    monkeypatch.chdir(project)

    def _run(*args):
        return main(list(args))

    return _run


@pytest.fixture
def workdir(project):
    work = project / "work"
    (work / "data").mkdir(parents=True)
    (work / "data" / "rows.csv").write_text("id,name\n1,alpha\n")
    (work / "notes.txt").write_text("remember the milk\n")
    return work


def archive_records(project):
    with Store(load_config(project / "devtool.toml").store_path) as store:
        return store.list("archive")


def prepend_setting(project, line):
    toml = project / "devtool.toml"
    toml.write_text(line + "\n" + toml.read_text())
    return toml


def test_export_command_prints_paths_and_summary(run, project, workdir, capsys):
    assert run("archive", "export", "bundle.tar.gz", "--src", "work") == 0
    lines = capsys.readouterr().out.splitlines()
    [record] = archive_records(project)
    assert lines == ["data/rows.csv", "notes.txt", f"exported 2 files (record {record.id})"]
    with tarfile.open(project / "bundle.tar.gz", "r:gz") as tar:
        names = sorted(m.name.removeprefix("./") for m in tar.getmembers() if m.isfile())
    assert names == ["data/rows.csv", "notes.txt"]


def test_export_defaults_to_project_root(run, project, tmp_path_factory, capsys):
    target = tmp_path_factory.mktemp("elsewhere") / "root.tar.gz"
    assert run("archive", "export", str(target)) == 0
    assert "devtool.toml" in capsys.readouterr().out.splitlines()
    assert target.is_file()


def test_export_refuses_archive_inside_source(run, project, workdir, capsys):
    assert run("archive", "export", "work/inside.tar.gz", "--src", "work") == 1
    assert capsys.readouterr().err.startswith("devtool: error: ")
    assert not (workdir / "inside.tar.gz").exists()
    assert archive_records(project) == []


def test_import_command_restores_files(run, project, workdir, capsys):
    assert run("archive", "export", "bundle.tar.gz", "--src", "work") == 0
    capsys.readouterr()
    assert run("archive", "import", "bundle.tar.gz", "restored") == 0
    lines = capsys.readouterr().out.splitlines()
    records = archive_records(project)
    assert lines == ["data/rows.csv", "notes.txt", f"imported 2 files (record {records[-1].id})"]
    assert (project / "restored" / "data" / "rows.csv").read_text() == "id,name\n1,alpha\n"
    assert (project / "restored" / "notes.txt").read_text() == "remember the milk\n"


def test_archive_runs_are_stored_as_records(run, project, workdir, capsys):
    assert run("archive", "export", "bundle.tar.gz", "--src", "work") == 0
    assert run("archive", "import", "bundle.tar.gz", "restored") == 0
    export_rec, import_rec = archive_records(project)
    archive = str((project / "bundle.tar.gz").resolve())
    files = ["data/rows.csv", "notes.txt"]
    assert (export_rec.kind, export_rec.name) == ("archive", "bundle.tar.gz")
    assert export_rec.payload == {"action": "export", "archive": archive, "source": str(workdir.resolve()),
                                  "files": files}
    assert import_rec.payload == {"action": "import", "archive": archive,
                                  "destination": str((project / "restored").resolve()), "files": files}
    capsys.readouterr()
    assert run("records", "list", "--kind", "archive") == 0
    listed = [line.split("\t")[:3] for line in capsys.readouterr().out.splitlines()]
    assert listed == [[str(export_rec.id), "archive", "bundle.tar.gz"],
                      [str(import_rec.id), "archive", "bundle.tar.gz"]]


def test_import_into_non_empty_directory_is_refused_by_default(run, project, workdir, capsys):
    assert load_config(project / "devtool.toml").archive_merge is False
    assert run("archive", "export", "bundle.tar.gz", "--src", "work") == 0
    target = project / "target"
    target.mkdir()
    (target / "keep.md").write_text("mine")
    capsys.readouterr()
    assert run("archive", "import", "bundle.tar.gz", "target") == 1
    assert capsys.readouterr().err.startswith("devtool: error: ")
    assert [p.name for p in target.iterdir()] == ["keep.md"]
    assert [r.payload["action"] for r in archive_records(project)] == ["export"]


def test_merge_setting_allows_import_into_non_empty_directory(run, project, workdir, capsys):
    toml = prepend_setting(project, "archive = {merge = true}")
    assert load_config(toml).archive_merge is True
    assert run("archive", "export", "bundle.tar.gz", "--src", "work") == 0
    target = project / "target"
    target.mkdir()
    (target / "keep.md").write_text("mine")
    assert run("archive", "import", "bundle.tar.gz", "target") == 0
    assert (target / "keep.md").read_text() == "mine"
    assert (target / "notes.txt").read_text() == "remember the milk\n"
    assert (target / "data" / "rows.csv").read_text() == "id,name\n1,alpha\n"


@pytest.mark.parametrize("line", ['archive = {merge = "yes"}', "archive = {merge = 1}", 'archive = "on"'])
def test_invalid_archive_setting_rejected(project, line):
    toml = prepend_setting(project, line)
    with pytest.raises(ConfigError):
        load_config(toml)


def test_unsafe_archive_exits_4_and_writes_nothing(run, project, capsys):
    with tarfile.open(project / "evil.tar.gz", "w:gz") as tar:
        for name, data in [("../evil.txt", b"evil"), ("ok.txt", b"ok")]:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    assert run("archive", "import", "evil.tar.gz", "landing") == 4
    captured = capsys.readouterr()
    err_lines = captured.err.splitlines()
    assert len(err_lines) == 1 and err_lines[0].startswith("devtool: unsafe archive: ")
    assert captured.out == ""
    landing = project / "landing"
    assert not landing.exists() or not any(landing.iterdir())
    assert not (project / "evil.txt").exists()
    assert archive_records(project) == []


def test_unreadable_archives_exit_1(run, project, capsys):
    (project / "plain.tar.gz").write_text("this is not an archive")
    assert run("archive", "import", "plain.tar.gz", "landing") == 1
    assert capsys.readouterr().err.startswith("devtool: error: ")
    assert run("archive", "import", "missing.tar.gz", "landing") == 1
    assert capsys.readouterr().err.startswith("devtool: error: ")
    assert archive_records(project) == []
