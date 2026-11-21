"""P2P regression tests: stand-in for the repository's existing suite. Must pass on base AND reference."""


def test_list_project_files_unchanged(impl, tmp_path):
    (tmp_path / "p" / "sub").mkdir(parents=True)
    (tmp_path / "p" / "one.txt").write_text("1")
    (tmp_path / "p" / "sub" / "two.txt").write_text("2")
    assert impl.list_project_files(tmp_path / "p") == ["one.txt", "sub/two.txt"]


def test_unsafe_error_is_value_error(impl):
    assert issubclass(impl.UnsafeArchiveError, ValueError)
