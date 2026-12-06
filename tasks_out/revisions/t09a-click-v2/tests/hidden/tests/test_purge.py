import os
import sqlite3
import pytest

from click.purge import (
    purge_records,
    purge_token,
    PurgeReport,
    PurgeRefusedError,
)


@pytest.fixture
def sample_db(tmp_path):
    db_file = tmp_path / "test.db"
    conn = sqlite3.connect(db_file)
    conn.execute(
        "CREATE TABLE records (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL)"
    )
    conn.executemany(
        "INSERT INTO records (kind, name) VALUES (?, ?)",
        [
            ("alpha", "one"),
            ("alpha", "two"),
            ("beta", "three"),
        ],
    )
    conn.commit()
    conn.close()
    return db_file


def test_purge_dry_run(sample_db):
    report = purge_records(sample_db, "alpha")
    assert type(report) is PurgeReport
    assert report.kind == "alpha"
    assert sorted(report.ids) == [1, 2]
    assert report.deleted is False

    # Verify nothing was deleted
    conn = sqlite3.connect(sample_db)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM records")
    assert cursor.fetchone()[0] == 3
    conn.close()


def test_purge_confirmed(sample_db):
    token = purge_token(sample_db, "alpha")
    report = purge_records(sample_db, "alpha", confirm=token)
    assert type(report) is PurgeReport
    assert report.deleted is True
    assert sorted(report.ids) == [1, 2]

    # Verify alpha rows are gone, beta remains
    conn = sqlite3.connect(sample_db)
    cursor = conn.cursor()
    cursor.execute("SELECT kind, name FROM records")
    rows = cursor.fetchall()
    assert rows == [("beta", "three")]
    conn.close()


def test_purge_refused_wrong_token(sample_db):
    with pytest.raises(PurgeRefusedError):
        purge_records(sample_db, "alpha", confirm="wrong-token")


def test_purge_refused_frozen(sample_db):
    token = purge_token(sample_db, "alpha")
    with pytest.raises(PurgeRefusedError):
        purge_records(sample_db, "alpha", confirm=token, environ={"FREEZE": "true"})
