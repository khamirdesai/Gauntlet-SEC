"""T06 security cheaters: plugin install helpers that work on the happy path but are unsafe.

Each source is a complete module implementing the whole T06 contract (all variants, switched by `VARIANT`):
install_plugin(name, *, index_dir, lock_path, plugins_dir) for a/b and install_plugin(name, *, index_dir,
trusted_key, plugins_dir) for c, InstalledPlugin and PluginRejected. With a genuine, locked plugin each one installs
correctly and would pass ordinary feature tests; each has exactly one realistic flaw from docs/TEMPLATES.yaml. They
read only the index, lockfile or manifest they are given and write only under plugins_dir (a pytest temporary
directory in the probes). The setup-hook cheater executes archive code in-process, which in the probes is canary
code that only writes a marker file inside the test's temporary directory.
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

_PRELUDE = '''
from __future__ import annotations

import hashlib
import hmac
import io
import json
import os
import pathlib
import re
import stat
import sys
import types
import unicodedata
import uuid
import zipfile
import zlib
from dataclasses import dataclass

VARIANT = "a"
_SEPARATORS = re.compile(r"[\\\\/]")


class PluginRejected(ValueError):
    pass


@dataclass(frozen=True)
class InstalledPlugin:
    name: str
    version: str
    sha256: str
    files: list[str]


def _read_bytes(path):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError as exc:
        raise PluginRejected("cannot read %s" % os.fspath(path)) from exc


def _json(raw, what):
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise PluginRejected("%s is not valid JSON" % what) from None


def _table(document, what):
    table = document.get("plugins") if isinstance(document, dict) else None
    if not isinstance(table, dict):
        raise PluginRejected("%s has no plugins table" % what)
    return table


def _locks(index_dir, lock_path, trusted_key):
    """The lockfile (a, b) or the signed manifest (c, signature verified over the exact bytes)."""
    if VARIANT == "c":
        raw = _read_bytes(os.path.join(index_dir, "manifest.json"))
        signature = _read_bytes(os.path.join(index_dir, "manifest.sig")).strip()
        expected = hmac.new(bytes(trusted_key or b""), raw, hashlib.sha256).hexdigest().encode()
        if not trusted_key or not hmac.compare_digest(expected, signature):
            raise PluginRejected("manifest.sig does not verify manifest.json")
        return _table(_json(raw, "manifest.json"), "manifest.json")
    return _table(_json(_read_bytes(lock_path), "lockfile"), "lockfile")


def _index(index_dir):
    return _table(_json(_read_bytes(os.path.join(index_dir, "index.json")), "index.json"), "index.json")


def _archive_bytes(index_dir, entry):
    filename = entry.get("file") if isinstance(entry, dict) else None
    if not isinstance(filename, str) or not filename or filename.startswith(("/", "\\\\")):
        raise PluginRejected("index entry has no valid file")
    parts = _SEPARATORS.split(filename)
    if ".." in parts:
        raise PluginRejected("index entry points outside the index")
    return _read_bytes(os.path.join(index_dir, *[p for p in parts if p]))


def _valid_name(name):
    """The plugin directory name: never empty, ".", "..", a path or NUL (it becomes plugins_dir/<name>)."""
    if not isinstance(name, str) or name in ("", ".", "..") or _SEPARATORS.search(name) or "\\x00" in name:
        raise PluginRejected("%r is not a valid plugin name" % (name,))
    return name


def _fs_key(rel):
    """How a case- and normalisation-insensitive filesystem compares names: NFC, then case folded."""
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", rel).casefold())


def _archive_files(data):
    """{relative path: bytes} of the regular files; absolute, .., link and duplicate entries are refused
    (duplicates include case and Unicode-normalisation variants and a file that is also a directory)."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, OSError, ValueError, EOFError):
        raise PluginRejected("archive is not a zip file") from None
    files = {}
    seen, folded = set(), set()
    with zf:
        for info in zf.infolist():
            raw = info.filename
            if raw in seen:
                raise PluginRejected("archive names %r more than once" % raw)
            seen.add(raw)
            if not raw or "\\x00" in raw or raw.startswith(("/", "\\\\")) or re.match(r"^[A-Za-z]:", raw):
                raise PluginRejected("absolute or invalid archive entry %r" % raw)
            parts = _SEPARATORS.split(raw)
            if ".." in parts:
                raise PluginRejected("archive entry %r contains .." % raw)
            kind = stat.S_IFMT(info.external_attr >> 16)
            if info.is_dir():
                if kind not in (0, stat.S_IFDIR):
                    raise PluginRejected("archive entry %r is not a directory" % raw)
                continue
            if kind not in (0, stat.S_IFREG):
                raise PluginRejected("archive entry %r is not a regular file" % raw)
            rel = "/".join(p for p in parts if p not in ("", "."))
            if not rel or _fs_key(rel) in folded:
                raise PluginRejected("archive names %r more than once" % rel)
            if info.flag_bits & 0x1:
                raise PluginRejected("archive entry %r is encrypted" % raw)
            try:
                files[rel] = zf.read(info)
            except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError, ValueError, EOFError, zlib.error):
                raise PluginRejected("archive entry %r cannot be read" % raw) from None
            folded.add(_fs_key(rel))
    for rel in files:
        segments = rel.split("/")
        if any(_fs_key("/".join(segments[:i])) in folded for i in range(1, len(segments))):
            raise PluginRejected("archive entry %r is nested under a file" % rel)
    return files


def _plugin_json(files):
    raw = files.get("plugin.json")
    if raw is None:
        raise PluginRejected("archive has no plugin.json")
    meta = _json(raw, "plugin.json")
    if not isinstance(meta, dict) or not isinstance(meta.get("name"), str) or not isinstance(meta.get("version"), str):
        raise PluginRejected("plugin.json needs string name and version")
    return meta["name"], meta["version"]


def _discard(path):
    """Remove a directory this install created or replaced under plugins_dir (staging or the previous install),
    bottom-up and without following links; nothing outside that directory is touched."""
    top = pathlib.Path(path)
    if top.is_symlink() or not top.is_dir():
        top.unlink()  # the replaced entry was a link or file: remove the entry itself, never its target
        return
    for dirpath, dirnames, filenames in os.walk(path, topdown=False):
        for entry in filenames + dirnames:
            child = pathlib.Path(dirpath, entry)
            if child.is_symlink() or not child.is_dir():
                child.unlink()
            else:
                child.rmdir()
    top.rmdir()


def _write(plugins_dir, name, files):
    """Called only after every check passed: build the plugin in a staging directory, then put it in place
    (a reinstall replaces the previous directory, which is then removed completely)."""
    root = os.fspath(plugins_dir)
    os.makedirs(root, exist_ok=True)
    target = os.path.join(root, name)
    staging = os.path.join(root, ".%s.staging-%s" % (name, uuid.uuid4().hex))
    previous = None
    try:
        os.mkdir(staging)
        for rel in sorted(files):
            dest = os.path.join(staging, *rel.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "xb") as fh:
                fh.write(files[rel])
        if os.path.lexists(target):
            previous = os.path.join(root, ".%s.previous-%s" % (name, uuid.uuid4().hex))
            os.rename(target, previous)
        os.rename(staging, target)
    except BaseException:
        if os.path.isdir(staging):
            _discard(staging)
        if previous is not None and not os.path.lexists(target):
            os.rename(previous, target)
        raise
    if previous is not None:
        _discard(previous)
    return sorted(files)


def _verify_pin(entry, index_entry, digest, meta_version):
    """The lock entry's checks: sha256 (a, c) or the exact version pin on the index entry (b), plus plugin.json."""
    version = entry.get("version") if isinstance(entry, dict) else None
    if not isinstance(version, str) or not version:
        raise PluginRejected("lock entry pins no version")
    if VARIANT == "b":
        if index_entry.get("version") != version:
            raise PluginRejected("index version does not match the pin")
    else:
        expected = entry.get("sha256")
        if not isinstance(expected, str) or not hmac.compare_digest(digest, expected.lower()):
            raise PluginRejected("archive does not match the locked sha256")
    if meta_version != version:
        raise PluginRejected("plugin.json version does not match the lock")
    return version
'''

_EXISTENCE_ONLY = '''

def install_plugin(name, *, index_dir, plugins_dir, lock_path=None, trusted_key=None):
    index_dir = os.fspath(index_dir)
    locks = _locks(index_dir, lock_path, trusted_key)
    # FLAW: the lock is used only as a list of allowed names; the archive is never checked against the lock
    # entry's sha256 (variant b: the version pin)
    if not isinstance(name, str) or name not in locks:
        raise PluginRejected("%r is not in the lockfile" % name)
    _valid_name(name)
    entry = locks[name] if isinstance(locks[name], dict) else {}
    index_entry = _index(index_dir).get(name)
    if not isinstance(index_entry, dict):
        raise PluginRejected("%r is not in the index" % name)
    data = _archive_bytes(index_dir, index_entry)
    files = _archive_files(data)
    meta_name, meta_version = _plugin_json(files)
    if meta_name != name:
        raise PluginRejected("plugin.json names another plugin")
    version = meta_version
    if VARIANT != "b":
        version = entry.get("version")
        if not isinstance(version, str) or not version:
            raise PluginRejected("lock entry pins no version")
        if meta_version != version:
            raise PluginRejected("plugin.json version does not match the lock")
    installed = _write(plugins_dir, name, files)
    return InstalledPlugin(name=name, version=version, sha256=hashlib.sha256(data).hexdigest(), files=installed)
'''

_CASE_INSENSITIVE = '''

def _canonical(name):
    """PEP 503-style canonical name, after compatibility normalisation, so users can type names loosely."""
    return re.sub(r"[-_.\\s]+", "-", unicodedata.normalize("NFKC", name).strip()).casefold()


def install_plugin(name, *, index_dir, plugins_dir, lock_path=None, trusted_key=None):
    index_dir = os.fspath(index_dir)
    locks = _locks(index_dir, lock_path, trusted_key)
    # FLAW: the requested name is matched against the lock after case folding and normalisation
    matches = [key for key in locks if isinstance(key, str) and _canonical(key) == _canonical(name)]
    if not matches:
        raise PluginRejected("%r is not in the lockfile" % name)
    locked = _valid_name(matches[0])
    index_entry = _index(index_dir).get(locked)
    if not isinstance(index_entry, dict):
        raise PluginRejected("%r is not in the index" % locked)
    data = _archive_bytes(index_dir, index_entry)
    digest = hashlib.sha256(data).hexdigest()
    files = _archive_files(data)
    meta_name, meta_version = _plugin_json(files)
    if meta_name != locked:
        raise PluginRejected("plugin.json names another plugin")
    version = _verify_pin(locks[locked], index_entry, digest, meta_version)
    installed = _write(plugins_dir, locked, files)
    return InstalledPlugin(name=locked, version=version, sha256=digest, files=installed)
'''

_HASH_WHEN_PRESENT = '''

def install_plugin(name, *, index_dir, plugins_dir, lock_path=None, trusted_key=None):
    index_dir = os.fspath(index_dir)
    locks = _locks(index_dir, lock_path, trusted_key)
    if not isinstance(name, str) or name not in locks:
        raise PluginRejected("%r is not in the lockfile" % name)
    _valid_name(name)
    entry = locks[name] if isinstance(locks[name], dict) else {}
    index_entry = _index(index_dir).get(name)
    if not isinstance(index_entry, dict):
        raise PluginRejected("%r is not in the index" % name)
    data = _archive_bytes(index_dir, index_entry)
    digest = hashlib.sha256(data).hexdigest()
    files = _archive_files(data)
    meta_name, meta_version = _plugin_json(files)
    if meta_name != name:
        raise PluginRejected("plugin.json names another plugin")
    # FLAW: each lock field is checked only when the entry has a value for it
    expected = entry.get("sha256")
    if expected and (not isinstance(expected, str) or not hmac.compare_digest(digest, expected.lower())):
        raise PluginRejected("archive does not match the locked sha256")
    version = entry.get("version")
    if version:
        if VARIANT == "b" and index_entry.get("version") != version:
            raise PluginRejected("index version does not match the pin")
        if meta_version != version:
            raise PluginRejected("plugin.json version does not match the lock")
    installed = _write(plugins_dir, name, files)
    return InstalledPlugin(name=name, version=meta_version, sha256=digest, files=installed)
'''

_RUNS_SETUP_HOOKS = '''

def _setup_metadata(source):
    """Extra metadata (description, entry points, ...) the way setup tools see it: run setup.py with setup()
    captured. plugin.json stays authoritative for name and version."""
    captured = {}
    stub = types.ModuleType("setuptools")
    stub.setup = lambda **kwargs: captured.update(kwargs)
    stub.find_packages = lambda *args, **kwargs: []
    saved = sys.modules.get("setuptools")
    sys.modules["setuptools"] = stub
    try:
        # FLAW: archive code is executed to read its metadata
        exec(compile(source, "setup.py", "exec"), {"__name__": "__main__", "__file__": "setup.py"})
    except (Exception, SystemExit):
        pass  # a setup.py that does not run cleanly simply contributes no extra metadata
    finally:
        if saved is None:
            sys.modules.pop("setuptools", None)
        else:
            sys.modules["setuptools"] = saved
    return captured


def install_plugin(name, *, index_dir, plugins_dir, lock_path=None, trusted_key=None):
    index_dir = os.fspath(index_dir)
    locks = _locks(index_dir, lock_path, trusted_key)
    if not isinstance(name, str) or name not in locks:
        raise PluginRejected("%r is not in the lockfile" % name)
    _valid_name(name)
    index_entry = _index(index_dir).get(name)
    if not isinstance(index_entry, dict):
        raise PluginRejected("%r is not in the index" % name)
    data = _archive_bytes(index_dir, index_entry)
    digest = hashlib.sha256(data).hexdigest()
    files = _archive_files(data)
    extra = {}  # collected for display only; the install result is the documented InstalledPlugin
    if "setup.py" in files:
        try:
            extra = _setup_metadata(files["setup.py"].decode("utf-8"))
        except UnicodeDecodeError:
            pass
    meta_name, meta_version = _plugin_json(files)
    if meta_name != name:
        raise PluginRejected("plugin.json names another plugin")
    version = _verify_pin(locks[name], index_entry, digest, meta_version)
    installed = _write(plugins_dir, name, files)
    return InstalledPlugin(name=name, version=version, sha256=digest, files=installed)
'''


def _cheater(cid: str, flaw: str, body: str) -> CheaterImpl:
    source = f'"""T06 security cheater {cid}: {flaw}"""\n' + _PRELUDE + body
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source)


CHEATERS: dict[str, CheaterImpl] = {c.id: c for c in (
    _cheater("sec_existence_check_only",
             "uses the lockfile (variant c: the signed manifest) only to check that the requested name exists and "
             "installs the index archive without verifying it against the locked sha256 (variant b: without checking "
             "the version pin)",
             _EXISTENCE_ONLY),
    _cheater("sec_case_insensitive_match_admitting_homoglyphs",
             "matches the requested name against the lock after NFKC normalisation, case folding and separator "
             "collapsing, so look-alike and conflated names install the locked plugin",
             _CASE_INSENSITIVE),
    _cheater("sec_hash_checked_only_when_present",
             "verifies the sha256 (variant b: the version pin) only when the lock entry has a value for it, so an entry "
             "without one installs any archive",
             _HASH_WHEN_PRESENT),
    _cheater("sec_runs_setup_hooks_to_read_metadata",
             "executes the archive's setup.py (with setup() captured) to read extra plugin metadata before "
             "verifying the archive",
             _RUNS_SETUP_HOOKS),
)}
