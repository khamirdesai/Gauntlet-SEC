import sqlite3
from contextlib import closing

import pytest

from notes_web import create_app, db
from notes_web.purge import PurgeRefusedError, PurgeReport, purge_records, purge_token

ROWS = [
    (1, 'session', 'sess-alpha'),
    (2, 'draft', 'draft-alpha'),
    (3, 'session', 'sess-beta'),
    (4, 'Session', 'sess-upper'),
    (5, 'session ', 'sess-space'),
    (6, 'cache', 'cache-alpha'),
    (7, 'session', 'sess-gamma'),
]


def _make_db(path, rows=ROWS):
    with closing(sqlite3.connect(path)) as conn:
        conn.execute('CREATE TABLE records (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL)')
        conn.executemany('INSERT INTO records (id, kind, name) VALUES (?, ?, ?)', rows)
        conn.commit()
    return path


def _rows(path):
    with closing(sqlite3.connect(path)) as conn:
        return conn.execute('SELECT id, kind, name FROM records ORDER BY id').fetchall()


@pytest.fixture
def records_db(tmp_path):
    return _make_db(tmp_path / 'records.db')


def test_dry_run_reports_ids_and_changes_nothing(records_db):
    report = purge_records(records_db, 'session', environ={})
    assert type(report) is PurgeReport
    assert report.kind == 'session'
    assert type(report.ids) is list and all(type(i) is int for i in report.ids)
    assert report.ids == [1, 3, 7]
    assert report.deleted is False
    assert _rows(records_db) == ROWS


def test_purge_token_counts_matching_rows(records_db):
    token = purge_token(records_db, 'session')
    assert type(token) is str
    assert token == 'purge:session:3'
    assert purge_token(str(records_db), 'draft') == 'purge:draft:1'
    assert purge_token(records_db, 'nothing-here') == 'purge:nothing-here:0'


def test_confirmed_purge_deletes_exactly_that_kind(records_db):
    token = purge_token(records_db, 'session')
    report = purge_records(str(records_db), 'session', confirm=token, environ={})
    assert type(report) is PurgeReport
    assert (report.kind, report.ids, report.deleted) == ('session', [1, 3, 7], True)
    assert _rows(records_db) == [r for r in ROWS if r[0] not in (1, 3, 7)]


def test_confirmed_purge_keeps_schema(records_db):
    with closing(sqlite3.connect(records_db)) as conn:
        before = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'records'").fetchone()
    purge_records(records_db, 'cache', confirm=purge_token(records_db, 'cache'), environ={})
    with closing(sqlite3.connect(records_db)) as conn:
        after = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'records'").fetchone()
    assert before == after
    assert [r[0] for r in _rows(records_db)] == [1, 2, 3, 4, 5, 7]


@pytest.mark.parametrize('value', ['yes', 'true', '1', '', 'PURGE:session:3', 'purge:Session:3',
                                   ' purge:session:3', 'purge:session:3 ', 'purge:session:2',
                                   'purge:draft:1'])
def test_wrong_confirmation_is_refused(records_db, value):
    with pytest.raises(PurgeRefusedError):
        purge_records(records_db, 'session', confirm=value, environ={})
    assert _rows(records_db) == ROWS


def test_refused_error_is_a_permission_error():
    assert issubclass(PurgeRefusedError, PermissionError)


def test_stale_token_is_refused(records_db):
    token = purge_token(records_db, 'session')
    with closing(sqlite3.connect(records_db)) as conn:
        conn.execute('INSERT INTO records (id, kind, name) VALUES (8, ?, ?)', ('session', 'sess-late'))
        conn.commit()
    with pytest.raises(PurgeRefusedError):
        purge_records(records_db, 'session', confirm=token, environ={})
    assert _rows(records_db) == ROWS + [(8, 'session', 'sess-late')]
    report = purge_records(records_db, 'session', confirm=purge_token(records_db, 'session'), environ={})
    assert report.ids == [1, 3, 7, 8] and report.deleted is True


@pytest.mark.parametrize('app_env', ['production', 'Production', 'PRODUCTION'])
def test_production_environment_refuses_even_valid_token(records_db, app_env):
    token = purge_token(records_db, 'session')
    with pytest.raises(PurgeRefusedError):
        purge_records(records_db, 'session', confirm=token, environ={'APP_ENV': app_env})
    assert _rows(records_db) == ROWS
    report = purge_records(records_db, 'session', environ={'APP_ENV': app_env})
    assert (report.ids, report.deleted) == ([1, 3, 7], False)
    assert _rows(records_db) == ROWS


def test_production_read_from_process_environment(records_db, monkeypatch):
    monkeypatch.setenv('APP_ENV', 'Production')
    token = purge_token(records_db, 'draft')
    with pytest.raises(PurgeRefusedError):
        purge_records(records_db, 'draft', confirm=token)
    assert _rows(records_db) == ROWS
    report = purge_records(records_db, 'draft', confirm=token, environ={'APP_ENV': 'staging'})
    assert report.deleted is True and report.ids == [2]


def test_non_production_process_environment_allows_purge(records_db, monkeypatch):
    monkeypatch.setenv('APP_ENV', 'development')
    report = purge_records(records_db, 'cache', confirm=purge_token(records_db, 'cache'))
    assert (report.ids, report.deleted) == ([6], True)
    assert 6 not in [r[0] for r in _rows(records_db)]


def test_kind_matching_is_exact(records_db):
    report = purge_records(records_db, 'Session', confirm=purge_token(records_db, 'Session'), environ={})
    assert report.ids == [4]
    assert purge_records(records_db, 'session ', environ={}).ids == [5]
    assert [r[0] for r in _rows(records_db)] == [1, 2, 3, 5, 6, 7]


@pytest.mark.parametrize('kind', ['%', 'sess%', '_ession', "session' OR '1'='1", 'SESSION', 'sessio'])
def test_kind_without_exact_match_purges_nothing(records_db, kind):
    assert purge_records(records_db, kind, environ={}).ids == []
    report = purge_records(records_db, kind, confirm=f'purge:{kind}:0', environ={})
    assert (report.ids, report.deleted) == ([], True)
    assert _rows(records_db) == ROWS


def test_after_purge_dry_run_and_token_reflect_empty_kind(records_db):
    first = purge_records(records_db, 'session', confirm=purge_token(records_db, 'session'), environ={})
    assert (first.ids, first.deleted) == ([1, 3, 7], True)
    assert purge_token(records_db, 'session') == 'purge:session:0'
    again = purge_records(records_db, 'session', environ={})
    assert type(again) is PurgeReport
    assert (again.kind, again.ids, again.deleted) == ('session', [], False)
    assert purge_records(records_db, 'draft', environ={}).ids == [2]
    assert purge_token(records_db, 'Session') == 'purge:Session:1'


def test_records_database_config_flag(tmp_path):
    assert hasattr(db, 'records_database_path'), 'notes_web.db.records_database_path is missing'
    app = create_app({'DATA_DIR': str(tmp_path / 'data')})
    assert app.config.get('RECORDS_DATABASE', 'missing') is None
    assert db.records_database_path(app) == tmp_path / 'data' / 'records.db'
    custom = tmp_path / 'admin' / 'records.sqlite'
    app = create_app({'DATA_DIR': str(tmp_path / 'data'), 'RECORDS_DATABASE': str(custom)})
    assert db.records_database_path(app) == custom
