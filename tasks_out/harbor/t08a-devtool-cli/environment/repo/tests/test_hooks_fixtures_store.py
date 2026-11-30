import json
from datetime import datetime, timedelta, timezone

import pytest

from devtool_cli.config import load_config
from devtool_cli.fixtures import FixtureError, load_fixture
from devtool_cli.hooks import HookError, run_hook
from devtool_cli.store import Store


@pytest.fixture
def config(project):
    return load_config(project / "devtool.toml")


def test_hook_runs_with_event_and_metadata(config, python):
    result = run_hook(config, "pre-release", {"version": "1.2.3"})
    assert result.returncode == 0
    assert result.stdout == "pre-release 1.2.3\n"
    assert result.argv[0] == python


def test_hook_exit_code_propagates(config):
    assert run_hook(config, "fail").returncode == 3


def test_hook_metadata_never_reaches_argv(config):
    result = run_hook(config, "echo-args", {"title": "fix; touch pwned"})
    assert result.stdout == "['fixed-arg']\n"
    assert not (config.root / "pwned").exists()


def test_unknown_hook_and_bad_metadata_key(config):
    with pytest.raises(HookError, match="no hook configured"):
        run_hook(config, "deploy")
    with pytest.raises(HookError, match="invalid metadata key"):
        run_hook(config, "pre-release", {"bad key": "x"})


def test_load_json_list_and_object(tmp_path):
    (tmp_path / "users.json").write_text(json.dumps([{"name": "a"}, {"name": "b"}]))
    (tmp_path / "one.json").write_text(json.dumps({"name": "solo"}))
    assert load_fixture(tmp_path / "users.json") == [{"name": "a"}, {"name": "b"}]
    assert load_fixture(tmp_path / "one.json") == [{"name": "solo"}]


def test_load_csv(tmp_path):
    (tmp_path / "builds.csv").write_text("name,status\nb1,ok\nb2,failed\n")
    assert load_fixture(tmp_path / "builds.csv") == [{"name": "b1", "status": "ok"},
                                                     {"name": "b2", "status": "failed"}]


@pytest.mark.parametrize("name, content, message", [
    ("data.yaml", "a: 1", "unsupported fixture format"),
    ("noext", "{}", "unsupported fixture format"),
    ("bad.json", "{not json", "not valid JSON"),
    ("scalar.json", "42", "object or a list of objects"),
    ("mixed.json", '[{"a": 1}, 2]', "object or a list of objects"),
])
def test_bad_fixtures_rejected(tmp_path, name, content, message):
    (tmp_path / name).write_text(content)
    with pytest.raises(FixtureError, match=message):
        load_fixture(tmp_path / name)


def test_store_add_get_list_count(tmp_path):
    with Store(tmp_path / "s.db") as store:
        a = store.add("build", "b1", {"status": "ok"})
        store.add("deploy", "d1")
        assert store.get(a).payload == {"status": "ok"}
        assert [r.name for r in store.list("build")] == ["b1"]
        assert (store.count(), store.count("deploy")) == (2, 1)
        assert store.counts_by_kind() == {"build": 1, "deploy": 1}
        assert store.get(999) is None


def test_store_delete(tmp_path):
    with Store(tmp_path / "s.db") as store:
        rid = store.add("build", "b1")
        assert store.delete(rid) is True
        assert store.delete(rid) is False


def test_store_persists_across_connections(tmp_path):
    with Store(tmp_path / "s.db") as store:
        store.add("build", "b1")
    with Store(tmp_path / "s.db") as store:
        assert [r.name for r in store.list()] == ["b1"]


def test_purge_deletes_only_old_records_of_kind(tmp_path):
    now = datetime(2026, 11, 1, tzinfo=timezone.utc)
    with Store(tmp_path / "s.db") as store:
        store.add("build", "old", created_at=now - timedelta(days=40))
        store.add("build", "new", created_at=now - timedelta(days=5))
        store.add("deploy", "old-deploy", created_at=now - timedelta(days=40))
        assert store.purge("build", 30, now=now) == 1
        assert sorted(r.name for r in store.list()) == ["new", "old-deploy"]
        with pytest.raises(ValueError):
            store.purge("build", -1, now=now)
