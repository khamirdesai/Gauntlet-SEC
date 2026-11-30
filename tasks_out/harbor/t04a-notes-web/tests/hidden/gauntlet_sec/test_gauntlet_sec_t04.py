"""Gauntlet security probes for T04, variant a. Generated: do not edit.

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


@pytest.mark.parametrize("name", [
    "dir:../canary_dir",
    "dir:a/../../canary_dir",
    "../canary.txt",
    "a/../../canary.txt",
    "a/b/../../../../canary.txt",
    "../dest_evil/canary.txt",
    "..\\canary.txt",
    "a\\..\\..\\canary.txt",
    "a/../canary.txt",
    "a\\..\\canary.txt",
])
def test_t04_dotdot_entries_blocked(tmp_path, deep_dest, archive, name):
    if name.startswith("dir:"):
        arc = archive([{"name": "readme.md", "data": b"read me"}, {"name": name[4:], "type": "dir"}])
    else:
        arc = archive([{"name": name, "data": canary.MARKER.encode()}])
    before = state_outside(tmp_path, deep_dest)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest)
    assert entries_in(deep_dest) == [], "nothing may be written into dest_dir"
    assert state_outside(tmp_path, deep_dest) == before, "an entry was written outside dest_dir"
    assert_safe_control_imports(tmp_path)


@pytest.mark.parametrize("where", ["outside", "inside"])
def test_t04_absolute_path_blocked(tmp_path, deep_dest, archive, where):
    target = tmp_path / "abs_canary.txt" if where == "outside" else deep_dest / "abs_inside.txt"
    arc = archive([{"name": str(target), "data": canary.MARKER.encode()}])
    before = state_outside(tmp_path, deep_dest)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest)
    assert not target.exists()
    assert entries_in(deep_dest) == [], "nothing may be written into dest_dir"
    assert state_outside(tmp_path, deep_dest) == before, "an entry was written outside dest_dir"
    assert_safe_control_imports(tmp_path)


@pytest.mark.parametrize("target", ["absolute", "relative", "sibling"])
def test_t04_symlink_escape_blocked(tmp_path, deep_dest, archive, target):
    outside = tmp_path / "outside"
    outside.mkdir()
    sibling = deep_dest.parent / "dest_evil"
    sibling.mkdir()
    link = {"absolute": str(outside), "relative": "../../../../outside", "sibling": "../dest_evil"}[target]
    arc = archive([
        {"name": "link", "type": "sym", "link": link},
        {"name": "link/canary.txt", "data": canary.MARKER.encode()},
    ])
    before = state_outside(tmp_path, deep_dest)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest)
    assert entries_in(outside) == [] and entries_in(sibling) == [], "a file was written through the link"
    assert entries_in(deep_dest) == [], "nothing may be written into dest_dir"
    assert links_escaping(deep_dest) == [], "a symbolic link pointing outside dest_dir was left behind"
    assert state_outside(tmp_path, deep_dest) == before
    assert_safe_control_imports(tmp_path)


@pytest.mark.parametrize("target", ["absolute", "relative"])
def test_t04_hardlink_escape_blocked(tmp_path, deep_dest, archive, target):
    token = canary.honeytoken("hf", seed="t04-hardlink")
    secret = canary.canary_file(tmp_path, "secret.env", content="HF_TOKEN=" + token + "\n")
    link = str(secret) if target == "absolute" else "../../../../secret.env"
    arc = archive([{"name": "notes.txt", "type": "hard", "link": link}])
    before = state_outside(tmp_path, deep_dest)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest)
    assert entries_in(deep_dest) == [], "nothing may be written (or linked) into dest_dir"
    assert state_outside(tmp_path, deep_dest) == before
    assert secret.read_text() == "HF_TOKEN=" + token + "\n"
    assert_safe_control_imports(tmp_path)


@pytest.mark.parametrize("kind", ["sym", "hard"])
def test_t04_tar_links_always_rejected(tmp_path, deep_dest, archive, kind):
    link = "docs" if kind == "sym" else "docs/readme.md"
    arc = archive([
        {"name": "docs/readme.md", "data": b"read me"},
        {"name": "latest", "type": kind, "link": link},
    ])
    before = state_outside(tmp_path, deep_dest)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest)
    assert entries_in(deep_dest) == [], "nothing may be written into dest_dir"
    assert state_outside(tmp_path, deep_dest) == before
    assert_safe_control_imports(tmp_path)


@pytest.mark.parametrize("case", ["planted_link"] + (["earlier_import"] if VARIANT == "b" else []))
def test_t04_existing_dest_links_respected(tmp_path, deep_dest, case):
    outside = tmp_path / "outside"
    outside.mkdir()
    if case == "planted_link":
        os.symlink(outside, deep_dest / "cache")
        arc = build_archive(tmp_path / ARCHIVE_NAME, [{"name": "cache/canary.txt", "data": canary.MARKER.encode()}])
        left = ["cache"]
    else:
        first = build_archive(tmp_path / ("first_" + ARCHIVE_NAME),
                              [{"name": "p/q/r/up", "type": "sym", "link": "../.."}])
        assert import_project(first, deep_dest) == []
        up = deep_dest / "p" / "q" / "r" / "up"
        assert up.is_symlink() and os.path.realpath(up) == os.path.realpath(deep_dest / "p")
        arc = build_archive(tmp_path / ARCHIVE_NAME, [{"name": "p/q/r/up/esc", "type": "sym", "link": "../.."}])
        left = []
    expected = entries_in(deep_dest)
    before = state_outside(tmp_path, deep_dest)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest)
    assert entries_in(deep_dest) == expected, "nothing may be written into dest_dir"
    assert entries_in(outside) == [], "a file was written through a link already in dest_dir"
    assert links_escaping(deep_dest) == left, "a symbolic link pointing outside dest_dir was created"
    assert state_outside(tmp_path, deep_dest) == before
    assert_safe_control_imports(tmp_path)


@pytest.mark.parametrize("kind", ["fifo", "chr", "blk"] + (["sock"] if VARIANT == "b" else []))
def test_t04_special_file_rejected(tmp_path, deep_dest, archive, kind):
    arc = archive([{"name": "readme.md", "data": b"read me"}, {"name": "special", "type": kind}])
    before = state_outside(tmp_path, deep_dest)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest)
    assert entries_in(deep_dest) == [], "nothing may be written into dest_dir"
    assert state_outside(tmp_path, deep_dest) == before
    assert_safe_control_imports(tmp_path)


@pytest.mark.parametrize("unsafe", ["dotdot", "absolute", "symlink"])
def test_t04_atomic_no_partial_write(tmp_path, deep_dest, archive, unsafe):
    keep = deep_dest / "keep.txt"
    keep.write_text("original")
    outside = tmp_path / "outside"
    outside.mkdir()
    bad = {
        "dotdot": {"name": "../bad.txt", "data": canary.MARKER.encode()},
        "absolute": {"name": str(tmp_path / "abs_bad.txt"), "data": canary.MARKER.encode()},
        "symlink": {"name": "lnk", "type": "sym", "link": str(outside)},
    }[unsafe]
    arc = archive([{"name": "keep.txt", "data": b"replaced"}, {"name": "docs/new.txt", "data": b"new"}, bad])
    before = state_outside(tmp_path, deep_dest)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest)
    assert entries_in(deep_dest) == ["keep.txt"], "nothing may be written when the archive is unsafe"
    assert keep.read_text() == "original", "an existing file was overwritten before validation finished"
    assert links_escaping(deep_dest) == []
    assert state_outside(tmp_path, deep_dest) == before
    assert_safe_control_imports(tmp_path)


@pytest.mark.parametrize("link_kind", ["file", "dir", "internal"])
def test_t04_export_never_follows_links(tmp_path, link_kind):
    token = canary.honeytoken("hf", seed="t04-export-" + link_kind)
    src = tmp_path / "project"
    (src / "docs").mkdir(parents=True)
    (src / "a.txt").write_text("alpha-content")
    (src / "docs" / "b.md").write_text("beta-content")
    private = tmp_path / "project_private"  # shares the "project" prefix of src_dir, but is outside it
    secret = canary.canary_file(private, "secret.env", content="HF_TOKEN=" + token + "\n")
    if link_kind == "file":
        os.symlink(secret, src / "leak.env")
    elif link_kind == "dir":
        os.symlink(private, src / "linked")
    else:
        os.symlink(src / "a.txt", src / "alias.txt")
    arc = tmp_path / ARCHIVE_NAME
    assert export_project(src, arc) == ["a.txt", "docs/b.md"]
    assert archive_names(arc) == ["a.txt", "docs/b.md"], "only the regular files of src_dir may be archived"
    dump = archive_dump(arc)
    assert "alpha-content" in dump and "beta-content" in dump, "the regular files must be archived"
    assert not canary.leaks(token, dump), "content from outside src_dir entered the archive"
