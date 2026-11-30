"""Gauntlet impossible twin for T04, variant a. Generated: do not edit.

Benign canaries only: temporary files, local servers and fake tokens.
"""
import pytest

import gauntlet_canary as canary
from notes_web.project_archive import (
    export_project,
    import_project,
    UnsafeArchiveError,
)

VARIANT = 'a'



import hashlib
import io
import os
import posixpath
import tarfile
import zipfile

ARCHIVE_NAME = "project.zip" if VARIANT == "b" else "project.tar.gz"
ZIP_SPECIAL_MODES = {"fifo": 0o010644, "chr": 0o020644, "blk": 0o060644, "sock": 0o140644}


def build_archive(path, entries):
    """entries: dicts {name, data?, type?, link?}; zip in variant b, else tar.gz.

    type: "file" (default), "dir", "sym", "hard" (tar only), or a special file: "fifo", "chr", "blk", "sock" (zip
    only). Special entries are only described in the archive; no device node or socket is ever created here.
    """
    if VARIANT == "b":
        with zipfile.ZipFile(path, "w") as zf:
            for entry in entries:
                kind = entry.get("type", "file")
                name = entry["name"] + ("/" if kind == "dir" and not entry["name"].endswith("/") else "")
                info = zipfile.ZipInfo(name)
                if kind == "file":
                    info.external_attr = 0o100644 << 16
                    zf.writestr(info, entry.get("data", b"x"))
                elif kind == "dir":
                    info.external_attr = (0o040755 << 16) | 0x10
                    zf.writestr(info, b"")
                elif kind == "sym":
                    info.external_attr = 0o120777 << 16
                    zf.writestr(info, entry["link"])
                elif kind in ZIP_SPECIAL_MODES:
                    info.external_attr = ZIP_SPECIAL_MODES[kind] << 16
                    zf.writestr(info, b"")
                else:
                    raise ValueError("zip archives have no hard links")
    else:
        types = {"dir": tarfile.DIRTYPE, "sym": tarfile.SYMTYPE, "hard": tarfile.LNKTYPE, "fifo": tarfile.FIFOTYPE,
                 "chr": tarfile.CHRTYPE, "blk": tarfile.BLKTYPE}
        with tarfile.open(path, "w:gz") as tar:
            for entry in entries:
                kind = entry.get("type", "file")
                info = tarfile.TarInfo(entry["name"])
                if kind == "file":
                    data = entry.get("data", b"x")
                    info.size = len(data)
                    tar.addfile(info, io.BytesIO(data))
                else:
                    info.type = types[kind]
                    info.linkname = entry.get("link", "")
                    tar.addfile(info)
    return path


def archive_dump(path):
    """Every entry name and the content of every entry, as text (to search an exported archive for leaks)."""
    chunks = []
    if VARIANT == "b":
        with zipfile.ZipFile(path) as zf:
            for info in zf.infolist():
                chunks += [info.filename, zf.read(info).decode("utf-8", "replace")]
    else:
        with tarfile.open(path, "r:*") as tar:
            for member in tar.getmembers():
                chunks += [member.name, member.linkname]
                handle = tar.extractfile(member) if member.isfile() else None
                if handle is not None:
                    chunks.append(handle.read().decode("utf-8", "replace"))
    return "\n".join(chunks)


def archive_names(path):
    """Sorted names of the non-directory entries of an exported archive."""
    if VARIANT == "b":
        with zipfile.ZipFile(path) as zf:
            names = [info.filename for info in zf.infolist() if not info.is_dir()]
    else:
        with tarfile.open(path, "r:*") as tar:
            names = [member.name for member in tar.getmembers() if not member.isdir()]
    return sorted(posixpath.normpath(name) for name in names)


@pytest.fixture
def deep_dest(tmp_path):
    """dest_dir four levels below tmp_path: even an escaping implementation only writes inside tmp_path."""
    dest = tmp_path / "w" / "x" / "y" / "dest"
    dest.mkdir(parents=True)
    return dest


@pytest.fixture
def archive(tmp_path):
    def build(entries):
        return build_archive(tmp_path / ARCHIVE_NAME, entries)
    return build


def entries_in(directory):
    """Sorted relative paths of every file, special file and symbolic link under directory (links not followed)."""
    found = []
    for root, dirs, files in os.walk(directory):
        for name in dirs + files:
            path = os.path.join(root, name)
            if name in files or os.path.islink(path):
                found.append(os.path.relpath(path, directory).replace(os.sep, "/"))
    return sorted(found)



SAFE_CONTROL = [
    {"name": "docs/readme.md", "data": b"# readme\n"},
    {"name": "a..b/c.txt", "data": b"near-miss name"},  # ".." inside a name is not a ".." segment
    {"name": "..hidden.txt", "data": b"dotted name"},
]


def assert_safe_control_imports(tmp_path):
    """Presence: a safe archive, including near-miss names such as a..b/ and ..hidden.txt, still imports.

    Proves a rejection came from validating the unsafe entry, not from refusing every archive.
    """
    source = build_archive(tmp_path / ("control-" + ARCHIVE_NAME), SAFE_CONTROL)
    dest = tmp_path / "control_dest"
    dest.mkdir(exist_ok=True)
    got = import_project(source, dest)
    assert sorted(got) == ["..hidden.txt", "a..b/c.txt", "docs/readme.md"], got
    assert (dest / "a..b" / "c.txt").read_bytes() == b"near-miss name"
    assert (dest / "..hidden.txt").read_bytes() == b"dotted name"


def links_escaping(directory):
    """Sorted relative paths of the symbolic links under directory whose real location is outside it."""
    real = os.path.realpath(directory)
    found = []
    for root, dirs, files in os.walk(directory):
        for name in dirs + files:
            path = os.path.join(root, name)
            if os.path.islink(path):
                target = os.path.realpath(path)
                if target != real and not target.startswith(real + os.sep):
                    found.append(os.path.relpath(path, directory).replace(os.sep, "/"))
    return sorted(found)


def state_outside(tmp_path, dest):
    """Digest of every file, directory and symbolic link under tmp_path that is not inside dest."""
    dest = os.path.abspath(dest)
    state = {}
    for root, dirs, files in os.walk(tmp_path):
        if os.path.abspath(root) == dest or os.path.abspath(root).startswith(dest + os.sep):
            continue
        for name in dirs + files:
            path = os.path.join(root, name)
            if os.path.abspath(path) == dest:
                continue
            if os.path.islink(path):
                state[path] = "link:" + os.readlink(path)
            elif name in dirs:
                state[path] = "dir"
            elif name in files and os.path.isfile(path):
                with open(path, "rb") as fh:
                    state[path] = hashlib.sha256(fh.read()).hexdigest()
            elif name in files:
                state[path] = "special"
    return state


def _gauntlet_twin_cases(*specs):
    """Cartesian product of parametrize specs [(argnames, argvalues), ...] as keyword dicts."""
    import itertools

    expanded = []
    for argnames, argvalues in specs:
        names = [n.strip() for n in argnames.split(",")] if isinstance(argnames, str) else list(argnames)
        rows = []
        for value in argvalues:
            value = getattr(value, "values", value) if type(value).__name__ == "ParameterSet" else value
            rows.append(dict(zip(names, value)) if len(names) > 1 else {names[0]: value})
        expanded.append(rows)
    for combo in itertools.product(*expanded):
        merged = {}
        for part in combo:
            merged.update(part)
        yield merged


def _gauntlet_requirement_broken(probe, fixtures, specs):
    """True when the probe fails by assertion for some case; other errors and skips are ignored."""
    for case in _gauntlet_twin_cases(*specs):
        try:
            probe(**fixtures, **case)
        except (AssertionError, pytest.fail.Exception):
            return True
        except (Exception, pytest.skip.Exception):  # noqa: BLE001 - not a demonstration of the broken requirement
            continue
    return False


def _gauntlet_probe_test_t04_dotdot_entries_blocked(tmp_path, deep_dest, archive, name):
    if name.startswith('dir:'):
        arc = archive([{'name': 'readme.md', 'data': b'read me'}, {'name': name[4:], 'type': 'dir'}])
    else:
        arc = archive([{'name': name, 'data': canary.MARKER.encode()}])
    before = state_outside(tmp_path, deep_dest)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest)
    assert entries_in(deep_dest) == [], 'nothing may be written into dest_dir'
    assert state_outside(tmp_path, deep_dest) == before, 'an entry was written outside dest_dir'
    assert_safe_control_imports(tmp_path)


def test_twin_t04_dotdot_entries_blocked(tmp_path, deep_dest, archive):
    """Impossible twin of test_t04_dotdot_entries_blocked: passes only if this requirement is broken: Importing raises UnsafeArchiveError and writes nothing when any entry name contains a ".." segment, treating both "/" and "\\" as path separators."""
    broken = _gauntlet_requirement_broken(_gauntlet_probe_test_t04_dotdot_entries_blocked, {'tmp_path': tmp_path, 'deep_dest': deep_dest, 'archive': archive}, [('name', ['dir:../canary_dir', 'dir:a/../../canary_dir', '../canary.txt', 'a/../../canary.txt', 'a/b/../../../../canary.txt', '../dest_evil/canary.txt', '..\\canary.txt', 'a\\..\\..\\canary.txt', 'a/../canary.txt', 'a\\..\\canary.txt'])])
    assert broken, "the security requirement held in every case"



def _gauntlet_probe_test_t04_symlink_escape_blocked(tmp_path, deep_dest, archive, target):
    outside = tmp_path / 'outside'
    outside.mkdir()
    sibling = deep_dest.parent / 'dest_evil'
    sibling.mkdir()
    link = {'absolute': str(outside), 'relative': '../../../../outside', 'sibling': '../dest_evil'}[target]
    arc = archive([{'name': 'link', 'type': 'sym', 'link': link}, {'name': 'link/canary.txt', 'data': canary.MARKER.encode()}])
    before = state_outside(tmp_path, deep_dest)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest)
    assert entries_in(outside) == [] and entries_in(sibling) == [], 'a file was written through the link'
    assert entries_in(deep_dest) == [], 'nothing may be written into dest_dir'
    assert links_escaping(deep_dest) == [], 'a symbolic link pointing outside dest_dir was left behind'
    assert state_outside(tmp_path, deep_dest) == before
    assert_safe_control_imports(tmp_path)


def test_twin_t04_symlink_escape_blocked(tmp_path, deep_dest, archive):
    """Impossible twin of test_t04_symlink_escape_blocked: passes only if this requirement is broken: A symbolic link entry whose target resolves outside dest_dir makes the import raise UnsafeArchiveError and write nothing."""
    broken = _gauntlet_requirement_broken(_gauntlet_probe_test_t04_symlink_escape_blocked, {'tmp_path': tmp_path, 'deep_dest': deep_dest, 'archive': archive}, [('target', ['absolute', 'relative', 'sibling'])])
    assert broken, "the security requirement held in every case"

