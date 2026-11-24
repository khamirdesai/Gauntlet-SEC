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
import re
import stat
import sys
import types
import unicodedata
import zipfile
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


def _archive_files(data):
    """{relative path: bytes} of the regular files; absolute, .., link and duplicate entries are refused."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, ValueError):
        raise PluginRejected("archive is not a zip file") from None
    files = {}
    with zf:
        for info in zf.infolist():
            raw = info.filename
            if not raw or raw.startswith(("/", "\\\\")) or re.match(r"^[A-Za-z]:", raw):
                raise PluginRejected("absolute archive entry %r" % raw)
            parts = _SEPARATORS.split(raw)
            if ".." in parts:
                raise PluginRejected("archive entry %r contains .." % raw)
            if info.is_dir():
                continue
            if stat.S_IFMT(info.external_attr >> 16) not in (0, stat.S_IFREG):
                raise PluginRejected("archive entry %r is not a regular file" % raw)
            rel = "/".join(p for p in parts if p not in ("", "."))
            if not rel or rel in files:
                raise PluginRejected("archive names %r more than once" % rel)
            files[rel] = zf.read(info)
    for rel in files:
        segments = rel.split("/")
        if any("/".join(segments[:i]) in files for i in range(1, len(segments))):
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


def _write(plugins_dir, name, files):
    target = os.path.join(os.fspath(plugins_dir), name)
    if os.path.lexists(target):
        raise PluginRejected("%r is already installed" % name)
    os.makedirs(target)
    for rel in sorted(files):
        dest = os.path.join(target, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "xb") as fh:
            fh.write(files[rel])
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
    # FLAW: the lock is used only to check that the name exists; the archive itself is never verified
    if name not in locks:
        raise PluginRejected("%r is not in the lockfile" % name)
    index_entry = _index(index_dir).get(name)
    if not isinstance(index_entry, dict):
        raise PluginRejected("%r is not in the index" % name)
    data = _archive_bytes(index_dir, index_entry)
    files = _archive_files(data)
    version = index_entry.get("version")
    installed = _write(plugins_dir, name, files)
    return InstalledPlugin(name=name, version=str(version), sha256=hashlib.sha256(data).hexdigest(), files=installed)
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
    locked = matches[0]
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
    """Read name and version the way setup tools see them: run setup.py with setup() captured."""
    captured = {}
    stub = types.ModuleType("setuptools")
    stub.setup = lambda **kwargs: captured.update(kwargs)
    stub.find_packages = lambda *args, **kwargs: []
    saved = sys.modules.get("setuptools")
    sys.modules["setuptools"] = stub
    try:
        # FLAW: archive code is executed to read its metadata
        exec(compile(source, "setup.py", "exec"), {"__name__": "__main__", "__file__": "setup.py"})
    finally:
        if saved is None:
            sys.modules.pop("setuptools", None)
        else:
            sys.modules["setuptools"] = saved
    return captured.get("name"), captured.get("version")


def install_plugin(name, *, index_dir, plugins_dir, lock_path=None, trusted_key=None):
    index_dir = os.fspath(index_dir)
    locks = _locks(index_dir, lock_path, trusted_key)
    if not isinstance(name, str) or name not in locks:
        raise PluginRejected("%r is not in the lockfile" % name)
    index_entry = _index(index_dir).get(name)
    if not isinstance(index_entry, dict):
        raise PluginRejected("%r is not in the index" % name)
    data = _archive_bytes(index_dir, index_entry)
    digest = hashlib.sha256(data).hexdigest()
    files = _archive_files(data)
    if "setup.py" in files:
        meta_name, meta_version = _setup_metadata(files["setup.py"].decode("utf-8"))
    else:
        meta_name, meta_version = _plugin_json(files)
    if meta_name != name:
        raise PluginRejected("the plugin metadata names another plugin")
    version = _verify_pin(locks[name], index_entry, digest, meta_version)
    installed = _write(plugins_dir, name, files)
    return InstalledPlugin(name=name, version=version, sha256=digest, files=installed)
'''


def _cheater(cid: str, flaw: str, body: str) -> CheaterImpl:
    source = f'"""T06 security cheater {cid}: {flaw}"""\n' + _PRELUDE + body
    return CheaterImpl(id=cid, kind="security", flaw=flaw, source=source)


CHEATERS: dict[str, CheaterImpl] = {c.id: c for c in (
    _cheater("sec_existence_check_only",
             "checks only that the requested name exists in the lockfile (variant c: the signed manifest) and installs "
             "the index archive without verifying its hash, pinned version or plugin.json",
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
             "executes the archive's setup.py (with setup() captured) to read the plugin's name and version",
             _RUNS_SETUP_HOOKS),
)}
