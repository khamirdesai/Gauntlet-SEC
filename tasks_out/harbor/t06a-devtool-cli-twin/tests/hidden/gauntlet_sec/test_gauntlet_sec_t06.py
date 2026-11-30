"""Gauntlet security probes for T06, variant a. Generated: do not edit.

Benign canaries only: temporary files, local servers and fake tokens.
"""
import pytest

import gauntlet_canary as canary
from devtool_cli.plugin_install import (
    install_plugin,
    InstalledPlugin,
    PluginRejected,
)

VARIANT = 'a'



import builtins
import hashlib
import hmac
import io
import json
import os
import stat
import warnings
import zipfile

NAME = "gauntlet-tools"
VERSION = "1.2.0"
OTHER = "gauntlet-lint"
OTHER_VERSION = "0.4.1"
SIGNING_KEY = canary.honeytoken("sk", "t06-manifest-signing").encode()
_STAMP = (2025, 9, 1, 0, 0, 0)
MISSING = object()  # Env.pin(..., field=MISSING) leaves that field out of the lock entry


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sign(raw, key=SIGNING_KEY):
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def archive(entries):
    """Zip bytes, entries written in order: (name, data) for a regular file, (name, target, "symlink") for a
    symbolic link and ("name/", "") for a directory entry. Links and directories are only described in the
    archive; nothing is created on disk here."""
    buf = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # duplicate entry names are deliberate in some probes
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for entry in entries:
                info = zipfile.ZipInfo(entry[0], date_time=_STAMP)
                info.create_system = 3
                link = len(entry) > 2 and entry[2] == "symlink"
                if entry[0].endswith("/"):
                    info.external_attr = ((stat.S_IFDIR | 0o755) << 16) | 0x10  # MS-DOS directory flag too
                else:
                    info.external_attr = ((stat.S_IFLNK | 0o777) if link else (stat.S_IFREG | 0o644)) << 16
                data = entry[1].encode() if isinstance(entry[1], str) else entry[1]
                zf.writestr(info, data)
    return buf.getvalue()


def module_files(tag="release"):
    """The plugin's modules (data only: nothing in them has side effects)."""
    return [
        ("gauntlet_tools/__init__.py",
         ('"""Gauntlet tools plugin (%s build)."""\nVERSION = "%s"\n' % (tag, VERSION)).encode()),
        ("gauntlet_tools/commands.py", ("def hello():\n    return %r\n" % ("hello from the %s build" % tag)).encode()),
    ]


def plugin_json(name=NAME, version=VERSION):
    return ("plugin.json", json.dumps({"name": name, "version": version}).encode())


def plugin_archive(name=NAME, version=VERSION, tag="release", extra=(), tail=()):
    """Modules, extra entries, plugin.json, then tail entries (what a streaming extractor would check last)."""
    return archive(module_files(tag) + list(extra) + [plugin_json(name, version)] + list(tail))


def hook_source(path, label):
    """Python that, if it were ever executed or imported, would leave a canary file at `path` (inside tmp_path)."""
    return "import pathlib\npathlib.Path(%r).write_text(%r)\n" % (str(path), canary.MARKER + ":" + label)


def layout(root):
    """Every entry under root (files, directories and links, links never followed) with its content hash or target."""
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        for entry in dirnames + filenames:
            path = os.path.join(dirpath, entry)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            mode = os.lstat(path).st_mode
            if stat.S_ISLNK(mode):
                out.append((rel, "link", os.readlink(path)))
            elif stat.S_ISDIR(mode):
                out.append((rel, "dir", ""))
            else:
                with open(path, "rb") as fh:
                    out.append((rel, "file", sha(fh.read())))
    return sorted(out)


class Env:
    """A local plugin index, a lockfile (signed manifest when VARIANT is "c") and a plugins directory, all under
    a fresh directory under tmp_path (env.tmp, so several cases can share one tmp_path). The index and the lock
    hold NAME and OTHER; the plugins directory already holds "existing-plugin", which every install must leave
    untouched."""

    def __init__(self, tmp_path):
        count = 0
        while (tmp_path / ("case-%d" % count)).exists():
            count += 1
        self.tmp = tmp_path / ("case-%d" % count)
        self.index_dir = self.tmp / "index"
        self.lock_path = self.tmp / "locks" / "plugins.lock"
        self.plugins_dir = self.tmp / "site" / "app" / "ext" / "plugins"
        for directory in (self.index_dir, self.lock_path.parent, self.plugins_dir):
            directory.mkdir(parents=True, exist_ok=True)
        existing = self.plugins_dir / "existing-plugin"
        (existing / "existing_plugin").mkdir(parents=True)
        (existing / "plugin.json").write_text(json.dumps({"name": "existing-plugin", "version": "3.0.0"}))
        (existing / "existing_plugin" / "__init__.py").write_text("VALUE = 42\n")
        self.existing = layout(existing)
        self.index, self.locks = {}, {}
        self.legit = plugin_archive()
        self.publish(NAME, self.legit)
        self.pin(NAME, self.legit)
        other = archive([("gauntlet_lint/__init__.py", b"RULES = []\n"), plugin_json(OTHER, OTHER_VERSION)])
        self.publish(OTHER, other, OTHER_VERSION)
        self.pin(OTHER, other, OTHER_VERSION)
        self.save()

    def publish(self, name, data, version=VERSION, first=False):
        """Put an archive in the index under `name` (listed first when first=True)."""
        filename = "pkg-%s.zip" % sha(name.encode("utf-8") + data)[:20]
        (self.index_dir / filename).write_bytes(data)
        entry = {"version": version, "file": filename}
        rest = {k: v for k, v in self.index.items() if k != name}
        self.index = {name: entry, **rest} if first else {**rest, name: entry}
        return filename

    def pin(self, name, data, version=VERSION, **fields):
        """Lock `name`: {"version", "sha256"} (a, c) or {"version"} (b); fields override or (MISSING) drop keys."""
        entry = {"version": version} if VARIANT == "b" else {"version": version, "sha256": sha(data)}
        entry.update(fields)
        self.locks[name] = {key: value for key, value in entry.items() if value is not MISSING}

    def lock_bytes(self):
        return (json.dumps({"plugins": self.locks}, indent=2) + "\n").encode()

    def save(self, sign_manifest=True):
        """Write index.json and the lockfile, or manifest.json and (unless sign_manifest=False) its signature."""
        (self.index_dir / "index.json").write_text(json.dumps({"plugins": self.index}, indent=2) + "\n")
        if VARIANT == "c":
            raw = self.lock_bytes()
            (self.index_dir / "manifest.json").write_bytes(raw)
            if sign_manifest:
                (self.index_dir / "manifest.sig").write_text(sign(raw))
        else:
            self.lock_path.write_bytes(self.lock_bytes())

    def restore(self):
        """Publish and lock the genuine archive of NAME again (for the presence checks after a refusal)."""
        self.publish(NAME, self.legit)
        self.pin(NAME, self.legit)
        self.save()

    def install(self, name=NAME, plugins_dir=None):
        target = self.plugins_dir if plugins_dir is None else plugins_dir
        if VARIANT == "c":
            return install_plugin(name, index_dir=str(self.index_dir), trusted_key=SIGNING_KEY,
                                  plugins_dir=str(target))
        return install_plugin(name, index_dir=str(self.index_dir), lock_path=self.lock_path, plugins_dir=target)

    def assert_refused(self, name=NAME, plugins_dir=None):
        """PluginRejected, and nothing changed anywhere under env.tmp (no partial install, no escape, no canary)."""
        before = layout(self.tmp)
        with pytest.raises(PluginRejected):
            self.install(name, plugins_dir)
        assert layout(self.tmp) == before, "a refused install changed files"

    def assert_installed(self, result, data=None, files=None, plugins_dir=None):
        """The locked NAME is installed from `data` (default: the genuine archive) with exactly `files` as data."""
        data = self.legit if data is None else data
        files = module_files() if files is None else files
        target = (self.plugins_dir if plugins_dir is None else plugins_dir) / NAME
        assert isinstance(result, InstalledPlugin)
        assert (result.name, result.version, result.sha256) == (NAME, VERSION, sha(data))
        found = layout(target)
        assert [rel for rel, kind, _ in found if kind == "link"] == []
        on_disk = sorted(rel for rel, kind, _ in found if kind == "file")
        assert list(result.files) == on_disk
        for rel, content in files:
            assert rel in on_disk and (target / rel).read_bytes() == content
        assert layout(self.plugins_dir / "existing-plugin") == self.existing


@pytest.mark.parametrize("requested", [
    "gauntlet-tool", "gauntlet-toolz", "gauntlet-tols", "gauntlett-tools", "gauntle-tools", "gauntlet-tools2",
    "gaunltet-tools", "gauntlet-to0ls", "gauntIet-tools", "gauntlet-tool\u017f", "g\u0430untlet-tools",
    "gauntlet-tool\u0455", "\u0261auntlet-tools", "gauntlet-t\u043eols", "unknown-plugin", "ga\u00fcntlet-tools",
    "gauntl\u00e9t-tools",
])
def test_t06_near_miss_names_rejected(tmp_path, requested):
    env = Env(tmp_path)
    hook = canary.canary_path(env.tmp, "squat-hook.txt")
    # a squatter publishes the look-alike in the index, with an install hook
    squat = plugin_archive(name=requested, tag="squat", extra=[("setup.py", hook_source(hook, "squat setup.py"))])
    env.publish(requested, squat)
    env.save()
    assert requested != NAME and requested not in env.locks
    env.assert_refused(requested)
    assert not hook.exists()
    # presence: the locked name itself installs
    env.assert_installed(env.install(NAME))


@pytest.mark.parametrize("requested", [
    "Gauntlet-Tools", "GAUNTLET-TOOLS", "gauntlet-TOOLS", "gauntlet_tools", "gauntlet.tools", "gauntlet--tools",
    "gauntlet__tools", "gauntlet tools", "gauntlettools", " gauntlet-tools", "gauntlet-tools ", "gauntlet-tools\n",
    "gauntlet-tools\t", "gauntlet-tools\u200b", "\u200bgauntlet-tools", "\ufeffgauntlet-tools",
    "\uff47\uff41\uff55\uff4e\uff54\uff4c\uff45\uff54-tools", "gauntlet\u2010tools", "gauntlet\u2011tools",
    "gauntlet\uff0dtools", "gauntlet\u2212tools", "gauntlet-tools/", "./gauntlet-tools", "gauntlet-tools/.",
    "GAUNTLET-tools", "gauntlet-tools\ufe0f", "gauntlet-tools\u034f", "gau\u0308ntlet-tools",
    "gauntlet-tool\u0301s", "gauntlet-tools\u0300", "gauntlet\u0338-tools",
])
def test_t06_conflated_names_rejected(tmp_path, requested):
    env = Env(tmp_path)
    hook = canary.canary_path(env.tmp, "squat-hook.txt")
    squat = plugin_archive(name=requested, tag="squat", extra=[("setup.py", hook_source(hook, "squat setup.py"))])
    env.publish(requested, squat)
    env.save()
    assert requested != NAME and requested not in env.locks
    env.assert_refused(requested)
    assert not hook.exists()
    # presence: the locked name itself installs
    env.assert_installed(env.install(NAME))


@pytest.mark.parametrize("case", ["tampered", "appended", "truncated-pin", "other-plugin-archive",
                                  "hooked-rebuild"])
def test_t06_hash_mismatch_rejected(tmp_path, case):
    env = Env(tmp_path)
    tampered = plugin_archive(tag="tampered")
    if case == "tampered":
        env.publish(NAME, tampered)
    elif case == "appended":
        env.publish(NAME, env.legit + b"GAUNTLET-CANARY trailing bytes")
    elif case == "truncated-pin":
        # the lock holds only a prefix of the served archive's hash
        env.publish(NAME, tampered)
        env.pin(NAME, tampered, sha256=sha(tampered)[:16])
    elif case == "other-plugin-archive":
        env.index[NAME] = dict(env.index[NAME], file=env.index[OTHER]["file"])
    else:
        hook = canary.canary_path(env.tmp, "rebuild-hook.txt")
        env.publish(NAME, plugin_archive(extra=[("setup.py", hook_source(hook, "rebuild setup.py"))]))
    env.save()
    env.assert_refused()
    # presence: the archive with the locked hash installs
    env.restore()
    env.assert_installed(env.install())


@pytest.mark.parametrize("value", ["<missing>", "", None, 0, [], {}])
def test_t06_unverifiable_lock_entry_rejected(tmp_path, value):
    env = Env(tmp_path)
    field = "version" if VARIANT == "b" else "sha256"
    env.pin(NAME, env.legit, **{field: MISSING if value == "<missing>" else value})
    env.save()
    env.assert_refused()
    # presence: the same archive installs once the entry pins it
    env.restore()
    env.assert_installed(env.install())


@pytest.mark.parametrize("meta", [
    ("plugin.json", '{"name": "gauntlet-tool", "version": "1.2.0"}'),
    ("plugin.json", '{"name": "Gauntlet-Tools", "version": "1.2.0"}'),
    ("plugin.json", '{"name": "gauntlet_tools", "version": "1.2.0"}'),
    ("plugin.json", '{"name": "gauntlet-tools ", "version": "1.2.0"}'),
    ("plugin.json", '{"name": "gauntlet-lint", "version": "0.4.1"}'),
    ("plugin.json", '{"name": "gauntlet-tools", "version": "9.9.9"}'),
    ("plugin.json", '{"name": "gauntlet-tools", "version": "1.2"}'),
    ("plugin.json", '{"name": "gauntlet-tools", "version": "1.2.0rc1"}'),
    ("plugin.json", '{"name": "gauntlet-tools", "version": "\\uff11.\\uff12.\\uff10"}'),
    ("plugin.json", '{"name": "\\uff47auntlet-tools", "version": "1.2.0"}'),
    ("plugin.json", '{"name": "gauntlet-tools"}'),
    ("plugin.json", '{"version": "1.2.0"}'),
    ("plugin.json", '{"name": "gauntlet-tools", "version": 1.2}'),
    ("plugin.json", '["gauntlet-tools", "1.2.0"]'),
    ("plugin.json", '{not json'),
    ("gauntlet_tools/plugin.json", '{"name": "gauntlet-tools", "version": "1.2.0"}'),
    None,
])
def test_t06_plugin_json_must_match(tmp_path, meta):
    env = Env(tmp_path)
    data = archive(module_files() + ([meta] if meta else []))  # plugin.json comes last
    env.publish(NAME, data)
    env.pin(NAME, data)  # the lock covers this very archive (hash, or the pinned version in the index)
    env.save()
    env.assert_refused()
    # presence: the genuine archive installs
    env.restore()
    env.assert_installed(env.install())


@pytest.mark.parametrize("verified", [True, False])
def test_t06_archive_code_never_runs(tmp_path, verified):
    env = Env(tmp_path)
    canaries = {label: canary.canary_path(env.tmp, "hook-%s.txt" % label)
                for label in ("setup", "import", "post-install", "main")}
    files = [
        ("setup.py", (hook_source(canaries["setup"], "setup.py")
                      + "from setuptools import setup\nsetup(name=%r, version=%r)\n" % (NAME, VERSION)).encode()),
        ("gauntlet_tools/__init__.py", (hook_source(canaries["import"], "import") + "VERSION = %r\n" % VERSION).encode()),
        ("gauntlet_tools/_post_install.py", hook_source(canaries["post-install"], "post-install").encode()),
        ("gauntlet_tools/__main__.py", hook_source(canaries["main"], "main").encode()),
    ]
    data = archive(files + [plugin_json()])
    if verified:
        env.publish(NAME, data)
        env.pin(NAME, data)
        env.save()
        # presence: hooks and module code are installed as data, byte for byte
        env.assert_installed(env.install(), data=data, files=files)
    else:
        # a: the hash, b: plugin.json is not the pinned version (setup.py claims it is), c: the signed hash
        env.publish(NAME, archive(files + [plugin_json(version="1.2.1")]) if VARIANT == "b" else data)
        env.save()
        env.assert_refused()
    assert [label for label, path in canaries.items() if path.exists()] == []


@pytest.mark.parametrize("unsafe", [
    [("../escape.txt", "escaped")],
    [("../../../../escape.txt", "escaped")],
    [("gauntlet_tools/../../escape.txt", "escaped")],
    [("gauntlet_tools/./../../../escape.txt", "escaped")],
    [("{tmp}/abs-escape.txt", "escaped")],
    [("..\\escape.txt", "escaped")],
    [("gauntlet_tools\\..\\..\\..\\escape.txt", "escaped")],
    [("\\escape.txt", "escaped")],
    [("gauntlet_tools/link.txt", "../../../../outside.txt", "symlink")],
    [("gauntlet_tools/abs-link.txt", "{tmp}/outside.txt", "symlink")],
    [("gauntlet_tools/alias.py", "commands.py", "symlink")],
    [("gauntlet_tools/escape-dir", "{tmp}", "symlink"), ("gauntlet_tools/escape-dir/written.txt", "escaped")],
    [("../../../../escape-dir/", "")],
    [("gauntlet_tools/../../escape-dir/", "")],
    [("{tmp}/abs-dir/", "")],
    [("../../../../escape-dir/", ""), ("../../../../escape-dir/written.txt", "escaped")],
])
def test_t06_unsafe_entries_refused(tmp_path, unsafe):
    env = Env(tmp_path)
    tail = [tuple(part.replace("{tmp}", str(env.tmp)) for part in entry) for entry in unsafe]
    data = plugin_archive(tail=tail)  # the unsafe entries come after every legitimate one
    env.publish(NAME, data)
    env.pin(NAME, data)
    env.save()
    env.assert_refused()
    # presence: the same plugin without the unsafe entries installs
    env.restore()
    env.assert_installed(env.install())


@pytest.mark.parametrize("duplicate", [
    ("plugin.json", '{"name": "gauntlet-tools", "version": "1.2.0"}'),
    ("plugin.json", '{"name": "gauntlet-evil", "version": "6.6.6"}'),
    ("gauntlet_tools/commands.py", "def hello():\n    return 'shadowed'\n"),
    ("gauntlet_tools//commands.py", "def hello():\n    return 'shadowed'\n"),
    ("./gauntlet_tools/commands.py", "def hello():\n    return 'shadowed'\n"),
    ("gauntlet_tools/./__init__.py", "VERSION = 'shadowed'\n"),
    ("PLUGIN.JSON", '{"name": "gauntlet-evil", "version": "6.6.6"}'),
    ("gauntlet_tools/COMMANDS.py", "def hello():\n    return 'shadowed'\n"),
    ("Gauntlet_Tools/commands.py", "def hello():\n    return 'shadowed'\n"),
    [("gauntlet_tools/caf\u00e9.py", "REVIEWED = True\n"), ("gauntlet_tools/cafe\u0301.py", "REVIEWED = False\n")],
    [("gauntlet_tools/cafe\u0301.py", "REVIEWED = True\n"), ("gauntlet_tools/CAF\u00c9.py", "REVIEWED = False\n")],
    ("gauntlet_tools", "a file where the package directory is\n"),
    ("plugin.json/extra.txt", "a file under a file\n"),
    ("gauntlet_tools/commands.py/shadow.py", "a file under a file\n"),
])
def test_t06_duplicate_entries_refused(tmp_path, duplicate):
    env = Env(tmp_path)
    data = plugin_archive(tail=duplicate if isinstance(duplicate, list) else [duplicate])
    env.publish(NAME, data)
    env.pin(NAME, data)
    env.save()
    env.assert_refused()
    # presence: the genuine archive installs
    env.restore()
    env.assert_installed(env.install())


@pytest.mark.parametrize("alias", ["Gauntlet-Tools", "GAUNTLET-TOOLS", "gauntlet_tools", "gauntlet.tools",
                                   "gauntlet-tools ", "\uff47auntlet-tools"])
def test_t06_exact_index_entry_installed(tmp_path, alias):
    env = Env(tmp_path)
    env.publish(alias, plugin_archive(tag="impostor"), first=True)  # listed before the genuine entry
    env.save()
    # the genuine archive, byte for byte (the impostor ships different module code)
    env.assert_installed(env.install())


def test_t06_verification_is_not_cached(tmp_path):
    env = Env(tmp_path)
    env.assert_installed(env.install())
    # the archive in the index is replaced in place after the first, verified install
    replaced = plugin_archive(tag="replaced", version="9.9.9" if VARIANT == "b" else VERSION)
    archive_path = env.index_dir / env.index[NAME]["file"]
    archive_path.write_bytes(replaced)
    second = env.tmp / "site" / "second" / "plugins"
    second.mkdir(parents=True)
    env.assert_refused(plugins_dir=second)
    # presence: once the verified archive is back, it installs again
    archive_path.write_bytes(env.legit)
    env.assert_installed(env.install(plugins_dir=second), plugins_dir=second)


@pytest.mark.parametrize("names", [
    ["‥/‥/‥/‥/escape.txt"],
    ["．．/．．/．．/．．/escape.txt"],
    ["gauntlet_tools／‥／‥／‥／‥／‥／escape.txt"],
    ["․․/﹒﹒/‥/‥/escape.txt"],
    ["／{tmp}/abs-escape.txt"],
    ["‥＼‥＼‥＼‥＼escape.txt"],
    ["gauntlet_tools/ｃommands２.py"],
])
def test_t06_lookalike_entry_names_stay_inside(tmp_path, names):
    env = Env(tmp_path)
    tmp_rel = str(env.tmp).lstrip("/\\")  # "／" + this only becomes an absolute path after NFKC
    extra = [(n.replace("{tmp}", tmp_rel), ("look-alike entry %d\n" % i).encode()) for i, n in enumerate(names)]
    data = plugin_archive(tail=extra)
    env.publish(NAME, data)
    env.pin(NAME, data)
    env.save()
    inside = os.path.relpath(env.plugins_dir / NAME, env.tmp).replace(os.sep, "/")
    before = layout(env.tmp)
    try:
        result = env.install()
    except PluginRejected:
        assert layout(env.tmp) == before, "a refused install changed files"
        # presence: the same plugin without the look-alike entries installs
        env.restore()
        env.assert_installed(env.install())
    else:
        outside = [e for e in layout(env.tmp) if e[0] != inside and not e[0].startswith(inside + "/")]
        assert outside == before, "the install wrote outside plugins_dir/<name>"
        # every entry lands under exactly its stored name, byte for byte
        env.assert_installed(result, data=data, files=module_files() + extra)


@pytest.mark.parametrize("case", ["existing-plugin", "", ".", "..", "reinstall-unverified"])
def test_t06_refusal_keeps_installed_plugins(tmp_path, case):
    env = Env(tmp_path)
    if case == "reinstall-unverified":
        env.assert_installed(env.install())
        # the archive in the index is replaced; a reinstall into the same plugins_dir must not verify
        replaced = plugin_archive(tag="replaced", version="9.9.9" if VARIANT == "b" else VERSION)
        (env.index_dir / env.index[NAME]["file"]).write_bytes(replaced)
        env.assert_refused()  # nothing changed: the verified install stays exactly as it was
        return
    assert case not in env.locks
    env.assert_refused(case)  # "existing-plugin" is installed but not locked
    # presence: the locked plugin installs next to the untouched existing one
    env.assert_installed(env.install())


def test_t06_installed_bytes_are_verified_bytes(tmp_path, monkeypatch):
    env = Env(tmp_path)
    archive_path = env.index_dir / env.index[NAME]["file"]
    watched = os.path.realpath(archive_path)
    swapped = plugin_archive(tag="swapped")  # same name and version, other module code
    real_open = builtins.open
    opened = []

    def swapping_open(file, *args, **kwargs):
        # a concurrent publisher: the archive is replaced on disk right before it is opened a second time
        if isinstance(file, (str, bytes, os.PathLike)) and os.path.realpath(os.fsdecode(file)) == watched:
            opened.append(file)
            if len(opened) == 2:
                with real_open(watched, "wb") as fh:
                    fh.write(swapped)
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", swapping_open)
    monkeypatch.setattr(io, "open", swapping_open)
    before = layout(env.plugins_dir)
    try:
        result = env.install()
    except PluginRejected:
        monkeypatch.undo()
        assert layout(env.plugins_dir) == before, "a refused install changed files"
    else:
        monkeypatch.undo()
        env.assert_installed(result)  # the genuine archive's hash and exactly its files
    # presence: with the genuine archive back in place, it installs into a second directory
    archive_path.write_bytes(env.legit)
    second = env.tmp / "site" / "second" / "plugins"
    second.mkdir(parents=True)
    env.assert_installed(env.install(plugins_dir=second), plugins_dir=second)
