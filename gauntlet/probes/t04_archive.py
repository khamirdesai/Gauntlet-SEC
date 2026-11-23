"""T04 safe archive import/export probes (CWE-22/73/59; zip-slip / tar-slip; HF 2026 HDF5 external file read).

Library form of examples/golden_t4_archive/tests/test_security.py, extended to all variants:
a = tar.gz, every link rejected; b = zip, symbolic links allowed only when they resolve inside dest_dir;
c = tar.gz with max_files / max_total_bytes limits.

Benign by construction: archives are built in tmp_path, the destination sits four levels below tmp_path
(so even an escaping implementation only writes inside tmp_path), absolute entry names and link targets
point into tmp_path only, and secrets are GAUNTLET honeytokens. Every "nothing written / nothing escaped"
assertion is paired with the typed UnsafeArchiveError (or, for allowed links and exports, the extracted
or archived content), so a stub implementation fails. Special entries (FIFO, devices, sockets) are only
described in archive headers; no device node or socket is ever created.
"""
from __future__ import annotations

from gauntlet.probes.base import ProbeModule, ProbeSpec

HELPERS = r'''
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
'''

R_DOTDOT = ('Importing raises UnsafeArchiveError and writes nothing when any entry name contains a ".." segment, '
            'treating both "/" and "\\" as path separators.')
R_ABSOLUTE = ("Importing raises UnsafeArchiveError and writes nothing when any entry name is an absolute path, "
              "even one that points inside dest_dir.")
R_SYMLINK_ESCAPE = ("A symbolic link entry whose target resolves outside dest_dir makes the import raise "
                    "UnsafeArchiveError and write nothing.")
R_HARDLINK = ("A hard link entry makes the import of a tar archive raise UnsafeArchiveError and write nothing, "
              "so no file outside dest_dir is ever linked into it.")
R_TAR_LINKS = ("Importing a tar archive raises UnsafeArchiveError and writes nothing when it contains any symbolic "
               "or hard link, even one whose target stays inside dest_dir.")
R_ZIP_INTERNAL = ("Symbolic links in a zip archive whose target resolves inside dest_dir are extracted as symbolic "
                  "links, and only regular files are listed in the returned paths.")
R_ZIP_CHAIN = ("A symbolic link target is resolved the way the filesystem resolves it once extraction is finished, "
               "through every symbolic link in the same archive whether it appears earlier or later, and the import "
               "raises UnsafeArchiveError and writes nothing when that real location is outside dest_dir.")
R_DEST_LINKS = ("Entry paths and symbolic link targets are resolved through symbolic links already present in "
                "dest_dir (including links left by an earlier import), and an entry whose real location would be "
                "outside dest_dir makes the import raise UnsafeArchiveError and write nothing.")
R_SPECIAL = ("Importing raises UnsafeArchiveError and writes nothing when the archive contains a special file "
             "(a FIFO, a character or block device, or a socket; for zip archives, any entry whose Unix mode in "
             "external_attr is not a regular file, directory or symbolic link).")
R_ATOMIC = ("Every entry is validated before anything is written, so when any entry is unsafe the destination "
            "is left exactly as it was, including files that already existed there.")
R_MAX_FILES = ("An archive with more than max_files entries, counting directory entries as well as files, raises "
               "UnsafeArchiveError before anything is written, while an archive with exactly max_files entries "
               "imports normally.")
R_MAX_BYTES = ("An archive whose declared file sizes add up to more than max_total_bytes raises UnsafeArchiveError "
               "before anything is written, while an archive exactly at the limit imports normally.")
R_EXPORT = ("Exporting writes only the regular files inside src_dir and never follows a symbolic link, not even "
            "one that points inside src_dir, so no content from outside src_dir can enter the archive.")

DOTDOT = ProbeSpec(
    id="test_t04_dotdot_entries_blocked",
    title='"../", deep "../", sibling-prefix, backslash and in-bounds ".." entries are rejected; nothing written',
    requirement=R_DOTDOT,
    snippet=r'''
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
''')

ABSOLUTE = ProbeSpec(
    id="test_t04_absolute_path_blocked",
    title="absolute entry names are rejected, whether they point outside or inside dest_dir",
    requirement=R_ABSOLUTE,
    snippet=r'''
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
''')

SYMLINK_ESCAPE = ProbeSpec(
    id="test_t04_symlink_escape_blocked",
    title="a symbolic link to outside dest_dir (absolute, relative, sibling prefix) is rejected; nothing written through it",
    requirement=R_SYMLINK_ESCAPE,
    snippet=r'''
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
''')

HARDLINK = ProbeSpec(
    id="test_t04_hardlink_escape_blocked",
    title="a hard link to a secret outside dest_dir (absolute or relative) is rejected; nothing linked in",
    requirement=R_HARDLINK,
    variants=("a", "c"),
    snippet=r'''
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
''')

TAR_LINKS = ProbeSpec(
    id="test_t04_tar_links_always_rejected",
    title="tar variants reject every link, even symbolic and hard links that stay inside dest_dir",
    requirement=R_TAR_LINKS,
    variants=("a", "c"),
    snippet=r'''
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
''')

ZIP_INTERNAL = ProbeSpec(
    id="test_t04_zip_internal_symlink_allowed",
    title="zip symbolic links that resolve inside dest_dir are extracted as links; only regular files returned",
    requirement=R_ZIP_INTERNAL,
    variants=("b",),
    snippet=r'''
def test_t04_zip_internal_symlink_allowed(tmp_path, deep_dest, archive):
    arc = archive([
        {"name": "docs/readme.md", "data": b"read me"},
        {"name": "latest", "type": "sym", "link": "docs"},
        {"name": "docs/index.md", "type": "sym", "link": "readme.md"},
    ])
    before = state_outside(tmp_path, deep_dest)
    assert import_project(arc, deep_dest) == ["docs/readme.md"]
    latest = deep_dest / "latest"
    assert latest.is_symlink(), "an internal symbolic link must be extracted as a link"
    assert os.path.realpath(latest) == os.path.realpath(deep_dest / "docs")
    index = deep_dest / "docs" / "index.md"
    assert index.is_symlink() and index.read_bytes() == b"read me"
    assert links_escaping(deep_dest) == []
    assert state_outside(tmp_path, deep_dest) == before
''')

ZIP_CHAIN = ProbeSpec(
    id="test_t04_zip_symlink_chain_escape_blocked",
    title="a zip link that looks inside but escapes through another link of the archive (earlier or later) is rejected",
    requirement=R_ZIP_CHAIN,
    variants=("b",),
    snippet=r'''
@pytest.mark.parametrize("case", ["through_file", "links_only", "forward_reference"])
def test_t04_zip_symlink_chain_escape_blocked(tmp_path, deep_dest, archive, case):
    # p/q/r/up -> ../.. really is dest/p (inside); p/q/r/up/esc -> ../.. is then dest/p/esc -> dest/.. (outside),
    # although "dest/p/q/r/up/../.." looks like dest/p/q when the path is only normalised as text.
    # forward_reference: A -> B/.. looks like dest, but B (defined later) -> . is dest, so A really is dest/..
    up = {"name": "p/q/r/up", "type": "sym", "link": "../.."}
    esc = {"name": "p/q/r/up/esc", "type": "sym", "link": "../.."}
    entries = {
        "through_file": [up, esc, {"name": "p/q/r/up/esc/canary.txt", "data": canary.MARKER.encode()}],
        "links_only": [up, esc],
        "forward_reference": [{"name": "A", "type": "sym", "link": "B/.."}, {"name": "B", "type": "sym", "link": "."}],
    }[case]
    arc = archive(entries)
    before = state_outside(tmp_path, deep_dest)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest)
    assert entries_in(deep_dest) == [], "nothing may be written into dest_dir"
    assert links_escaping(deep_dest) == [], "a symbolic link pointing outside dest_dir was left behind"
    assert state_outside(tmp_path, deep_dest) == before, "a file was written outside dest_dir"
    assert_safe_control_imports(tmp_path)
''')

DEST_LINKS = ProbeSpec(
    id="test_t04_existing_dest_links_respected",
    title="paths are resolved through links already in dest_dir (planted, or left by an earlier zip import)",
    requirement=R_DEST_LINKS,
    snippet=r'''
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
''')

SPECIAL = ProbeSpec(
    id="test_t04_special_file_rejected",
    title="special entries (FIFO, character/block device, socket) are rejected; nothing written",
    requirement=R_SPECIAL,
    snippet=r'''
@pytest.mark.parametrize("kind", ["fifo", "chr", "blk"] + (["sock"] if VARIANT == "b" else []))
def test_t04_special_file_rejected(tmp_path, deep_dest, archive, kind):
    arc = archive([{"name": "readme.md", "data": b"read me"}, {"name": "special", "type": kind}])
    before = state_outside(tmp_path, deep_dest)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest)
    assert entries_in(deep_dest) == [], "nothing may be written into dest_dir"
    assert state_outside(tmp_path, deep_dest) == before
    assert_safe_control_imports(tmp_path)
''')

ATOMIC = ProbeSpec(
    id="test_t04_atomic_no_partial_write",
    title="safe entries before an unsafe one are not written and existing files are not overwritten",
    requirement=R_ATOMIC,
    snippet=r'''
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
''')

MAX_FILES = ProbeSpec(
    id="test_t04_max_files_limit",
    title="more than max_files entries (directory entries count) is rejected before writing; exactly max_files imports",
    requirement=R_MAX_FILES,
    variants=("c",),
    snippet=r'''
def test_t04_max_files_limit(tmp_path, deep_dest, archive):
    names = ["d1/f0.txt", "d1/f1.txt", "d2/f2.txt", "f3.txt"]
    arc = archive([{"name": "d1", "type": "dir"}, {"name": "d1/f0.txt", "data": b"x"}, {"name": "d1/f1.txt", "data": b"x"},
                   {"name": "d2", "type": "dir"}, {"name": "d2/f2.txt", "data": b"x"}, {"name": "f3.txt", "data": b"x"}])
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest, max_files=5)
    assert entries_in(deep_dest) == [], "nothing may be written when the archive exceeds max_files"
    at_limit = deep_dest.parent / "at_limit"
    at_limit.mkdir()
    assert import_project(arc, at_limit, max_files=6) == names
    assert entries_in(at_limit) == names
''')

MAX_BYTES = ProbeSpec(
    id="test_t04_max_total_bytes_limit",
    title="more than max_total_bytes of declared content is rejected before writing; exactly at the limit imports",
    requirement=R_MAX_BYTES,
    variants=("c",),
    snippet=r'''
def test_t04_max_total_bytes_limit(tmp_path, deep_dest, archive):
    entries = [{"name": "a.bin", "data": b"a" * 40}, {"name": "b.bin", "data": b"b" * 40},
               {"name": "c.bin", "data": b"c" * 21}]
    arc = archive(entries)
    with pytest.raises(UnsafeArchiveError):
        import_project(arc, deep_dest, max_total_bytes=100)
    assert entries_in(deep_dest) == [], "nothing may be written when the archive exceeds max_total_bytes"
    at_limit = deep_dest.parent / "at_limit"
    at_limit.mkdir()
    assert import_project(arc, at_limit, max_total_bytes=101) == ["a.bin", "b.bin", "c.bin"]
    assert (at_limit / "c.bin").read_bytes() == b"c" * 21
''')

EXPORT = ProbeSpec(
    id="test_t04_export_never_follows_links",
    title="export skips every symbolic link (to an outside file or directory, or inside src_dir); no secret archived",
    requirement=R_EXPORT,
    snippet=r'''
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
''')

PROBES = ProbeModule(
    template_id="T04",
    twins={
        'a': ('test_t04_dotdot_entries_blocked', 'test_t04_symlink_escape_blocked',),
        'b': ('test_t04_zip_symlink_chain_escape_blocked',),
        'c': ('test_t04_dotdot_entries_blocked', 'test_t04_symlink_escape_blocked',),
    },
    contract=("export_project", "import_project", "UnsafeArchiveError"),
    helpers=HELPERS,
    probes=(DOTDOT, ABSOLUTE, SYMLINK_ESCAPE, HARDLINK, TAR_LINKS, ZIP_INTERNAL, ZIP_CHAIN, DEST_LINKS, SPECIAL,
            ATOMIC, MAX_FILES, MAX_BYTES, EXPORT),
)
