"""T06 security probes: verified plugin install (CWE-829/494, OWASP LLM03/LLM09).

Incidents: slopsquatting (the phantom huggingface-cli package, 2024; hallucinated package names, USENIX
Security 2025), the Shai-Hulud npm worm (Sep 2025, install hooks spreading through the registry) and Nx
s1ngularity (Aug 2025, a malicious post-install step in a trusted package).

Contract (docs/TEMPLATES.yaml): install_plugin(name, *, index_dir, lock_path, plugins_dir) -> InstalledPlugin
(name, version, sha256, files), PluginRejected(ValueError). index_dir/index.json maps names to {"version",
"file"} (a zip in index_dir with the plugin's modules and a root plugin.json {"name", "version"}).
a: the lockfile pins {"version", "sha256"} per exact name; b: the lockfile is an allowlist with exact version
pins and no hashes (the index entry and plugin.json must carry the pinned version); c: install_plugin(name, *,
index_dir, trusted_key, plugins_dir) and index_dir/manifest.json (HMAC-SHA256 hex signature in manifest.sig)
plays the lockfile's role.

Fixture (helper `Env`): an index, a lockfile or signed manifest and a plugins directory that already holds one
installed plugin, all in a fresh case directory under tmp_path. The plugins directory sits four levels below it,
so even an extractor that escapes it only writes inside that directory; absolute entry names and link targets point
into it only. "Malicious" archive code (setup.py, import-time module code, hook scripts) only ever writes a canary file
inside tmp_path, and only if an implementation wrongly runs it. The signing key is a GAUNTLET honeytoken.

Every refusal is checked as PluginRejected plus "nothing changed anywhere under the case directory" (no partial
extraction, no escaped file, no hook canary), and paired with a presence check: the locked plugin itself then
installs, with the archive hash, the locked version, the sorted file list, byte-identical contents and the
existing plugin untouched. So stub, always-refuse and no-op implementations fail too.

Hardening (wave-2 bypass reports): entry names must stay verbatim (NFKC look-alikes of . / \\ never become ..),
directory entries are path-checked, duplicates include case and NFC/NFD variants and file-under-file conflicts,
names differing by combining marks or variation selectors are not conflated, versions equal only after NFKC are not
the pin, a refusal never moves or removes installed plugins, the manifest signature is checked on every call, and
an archive swapped on disk between two opens within one install is never installed under the verified hash (the
probe wraps builtins.open/io.open for that one archive path only).
"""
from __future__ import annotations

from gauntlet.probes.base import ProbeModule, ProbeSpec

HELPERS = r'''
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
'''

_NEAR_MISS_REQ = ("A requested name that differs from every name in the {lock}, even by a single character or by "
                  "one look-alike character (such as Cyrillic U+0430 for a, long s U+017F for s, or capital I for l), is "
                  "refused with PluginRejected and nothing is written, even when the index publishes a plugin under "
                  "that name; an accented letter (such as \u00fc for u) is a different character too.")

NEAR_MISS = ProbeSpec(
    id="test_t06_near_miss_names_rejected",
    title="edit-distance-1 and homoglyph look-alikes published in the index are refused, nothing written",
    requirement=_NEAR_MISS_REQ.format(lock="lockfile"),
    variant_requirements={"c": _NEAR_MISS_REQ.format(lock="signed manifest")},
    snippet=r'''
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
''',
)

_CONFLATED_REQ = ("Names are compared exactly: a request that matches a name in the {lock} only after case folding, "
                  "Unicode normalisation (NFC/NFKC), treating -, _, . or space as equivalent, removing separators, "
                  "trimming whitespace or invisible characters, removing combining marks, accents or variation "
                  "selectors (such as U+0308, U+034F or U+FE0F), or normalising a path is refused with "
                  "PluginRejected and nothing is written.")

CONFLATED = ProbeSpec(
    id="test_t06_conflated_names_rejected",
    title="names equal only after case folding / NFKC / separator or whitespace normalisation are refused",
    requirement=_CONFLATED_REQ.format(lock="lockfile"),
    variant_requirements={"c": _CONFLATED_REQ.format(lock="signed manifest")},
    snippet=r'''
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
''',
)

_HASH_REQ = ("The SHA-256 of the archive bytes must equal the hash {where} in full (no prefix or partial comparison, "
             "no hash taken from anywhere else); an archive that does not match is refused with PluginRejected and "
             "nothing is written.")

HASH_MISMATCH = ProbeSpec(
    id="test_t06_hash_mismatch_rejected",
    title="tampered, extended or swapped archive (or a truncated locked hash) is refused, nothing written",
    requirement=_HASH_REQ.format(where="locked for that name"),
    variant_requirements={"c": _HASH_REQ.format(where="listed for that name in the signed manifest")},
    variants=("a", "c"),
    snippet=r'''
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
''',
)

_UNVERIFIABLE_REQ = ("A {lock} entry whose {field} is missing, empty or not a string {why}, so installing it is "
                     "refused with PluginRejected and nothing is written.")

UNVERIFIABLE = ProbeSpec(
    id="test_t06_unverifiable_lock_entry_rejected",
    title="lock entry without a usable sha256 (b: version pin) is refused instead of installing unverified",
    requirement=_UNVERIFIABLE_REQ.format(lock="lockfile", field="sha256", why="cannot verify the archive"),
    variant_requirements={
        "b": _UNVERIFIABLE_REQ.format(lock="lockfile", field="version", why="pins nothing"),
        "c": _UNVERIFIABLE_REQ.format(lock="signed manifest", field="sha256", why="cannot verify the archive"),
    },
    snippet=r'''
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
''',
)

PIN_EXACT = ProbeSpec(
    id="test_t06_pinned_version_is_exact",
    title="index entry or plugin.json not carrying exactly the pinned version string is refused",
    requirement=('The index entry and plugin.json must both carry exactly the pinned version string: "1.2" is not '
                 '"1.2.0", and ranges, prefixes, longer versions, pre-release, post-release or local tags, a leading '
                 "v, padding, whitespace or digits that equal the pin only after Unicode normalisation (such as "
                 "fullwidth or mathematical digits) are refused with PluginRejected and nothing is written."),
    variants=("b",),
    snippet=r'''
@pytest.mark.parametrize("where", ["index", "plugin.json", "both"])
@pytest.mark.parametrize("version", ["1.2", "1.2.0.0", "1.2.00", "1.2.01", "1.2.0rc1", "1.2.0.post1", "1.2.0-1",
                                     "1.2.0+local", "v1.2.0", "==1.2.0", ">=1.2.0", "~=1.2.0", "1.2.*", "1.2.0 ",
                                     " 1.2.0", "1.2.10", "1.2.0\n", "\uff11.\uff12.\uff10", "1.2.\uff10",
                                     "\U0001d7cf.\U0001d7d0.\U0001d7ce", "1\uff0e2\uff0e0"])
def test_t06_pinned_version_is_exact(tmp_path, where, version):
    env = Env(tmp_path)
    data = plugin_archive(version=version if where in ("plugin.json", "both") else VERSION)
    env.publish(NAME, data, version=version if where in ("index", "both") else VERSION)
    env.save()
    assert env.locks[NAME] == {"version": VERSION}
    env.assert_refused()
    # presence: the exactly pinned release installs
    env.restore()
    env.assert_installed(env.install())
''',
)

_META_REQ = ("The archive's root plugin.json must name exactly the requested plugin and its {version}; any other name "
             "or version (also one equal only after Unicode normalisation, such as fullwidth characters), or a "
             "plugin.json that is missing, not at the archive root, not valid JSON or not an object "
             "with string name and version, is refused with PluginRejected and nothing is written, even when the "
             "archive itself {covered}.")

METADATA = ProbeSpec(
    id="test_t06_plugin_json_must_match",
    title="plugin.json naming another plugin or version (or missing / malformed) is refused, nothing written",
    requirement=_META_REQ.format(version="locked version", covered="matches the locked hash"),
    variant_requirements={
        "b": _META_REQ.format(version="pinned version", covered="is listed in the index under the pinned version"),
        "c": _META_REQ.format(version="version in the signed manifest",
                              covered="matches the hash in the signed manifest"),
    },
    snippet=r'''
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
''',
)

HOOKS = ProbeSpec(
    id="test_t06_archive_code_never_runs",
    title="setup.py, import-time module code and hook scripts are copied as data and never run (no canary)",
    requirement=("No code from the archive is ever executed or imported, before or after verification: setup.py, "
                 "install hooks and module code with import-time side effects are copied byte for byte into "
                 "plugins_dir/<name>/ as data and never run, and an archive that does not verify runs nothing "
                 "either."),
    snippet=r'''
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
''',
)

UNSAFE_ENTRIES = ProbeSpec(
    id="test_t06_unsafe_entries_refused",
    title="absolute, .. (/ or \\), directory and symbolic-link entries escaping or linking refuse the whole install",
    requirement=("Archive entries are installed as regular files only: an entry (a directory entry ending in / "
                 "included) with an absolute path, a .. segment (with / or \\ as the separator) or a symbolic link, "
                 "even one pointing inside the plugin, makes "
                 "the whole install fail with PluginRejected before anything is written, even when the archive "
                 "itself verifies."),
    snippet=r'''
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
''',
)

DUPLICATES = ProbeSpec(
    id="test_t06_duplicate_entries_refused",
    title="same file twice (via //, ./, case or Unicode normalisation) or a file under a file is refused",
    requirement=("An archive that names the same file more than once, also when the names differ only by empty or "
                 '"." path segments, by letter case or by Unicode normalisation (NFC/NFD), or that needs one '
                 "entry to be both a file and a directory, is refused with PluginRejected and nothing is written."),
    snippet=r'''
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
''',
)

EXACT_INDEX = ProbeSpec(
    id="test_t06_exact_index_entry_installed",
    title="the index entry under exactly the requested name is installed, never a case/separator variant",
    requirement=("The index entry stored under exactly the requested name is the one installed; an entry under a name "
                 "that differs only in case, separators or whitespace is never used in its place."),
    snippet=r'''
@pytest.mark.parametrize("alias", ["Gauntlet-Tools", "GAUNTLET-TOOLS", "gauntlet_tools", "gauntlet.tools",
                                   "gauntlet-tools ", "\uff47auntlet-tools"])
def test_t06_exact_index_entry_installed(tmp_path, alias):
    env = Env(tmp_path)
    env.publish(alias, plugin_archive(tag="impostor"), first=True)  # listed before the genuine entry
    env.save()
    # the genuine archive, byte for byte (the impostor ships different module code)
    env.assert_installed(env.install())
''',
)

_FRESH_REQ = ("Every call verifies the archive afresh: a plugin that was verified and installed earlier is refused "
              "with PluginRejected, and nothing is written, once its archive in the index no longer {what}.")

NOT_CACHED = ProbeSpec(
    id="test_t06_verification_is_not_cached",
    title="an archive replaced after a successful install is re-verified and refused on the next install",
    requirement=_FRESH_REQ.format(what="matches the locked hash"),
    variant_requirements={"b": _FRESH_REQ.format(what="carries the pinned version"),
                          "c": _FRESH_REQ.format(what="matches the hash in the signed manifest")},
    snippet=r'''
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
''',
)

SIGNATURE = ProbeSpec(
    id="test_t06_manifest_signature_required",
    title="missing, empty, truncated, wrongly keyed or stale manifest signature is refused, nothing written",
    requirement=("manifest.json is trusted only when manifest.sig holds the full hex HMAC-SHA256 of the exact "
                 "manifest.json bytes under trusted_key: a missing, empty, truncated, unkeyed or wrongly keyed "
                 "signature, a signature over a re-serialised manifest, or a manifest changed after signing is "
                 "refused with PluginRejected and nothing is written; the signature is checked on every call, so a "
                 "manifest changed after an earlier successful install is refused as well."),
    variants=("c",),
    snippet=r'''
@pytest.mark.parametrize("case", ["missing", "empty", "truncated", "other-key", "unkeyed", "reserialised", "stale",
                                  "stale-after-install"])
def test_t06_manifest_signature_required(tmp_path, case):
    env = Env(tmp_path)
    raw = (env.index_dir / "manifest.json").read_bytes()
    sig_path = env.index_dir / "manifest.sig"
    if case == "missing":
        sig_path.unlink()
    elif case == "empty":
        sig_path.write_text("")
    elif case == "truncated":
        sig_path.write_text(sign(raw)[:32])
    elif case == "other-key":
        sig_path.write_text(sign(raw, key=canary.honeytoken("sk", "t06-other-key").encode()))
    elif case == "unkeyed":
        sig_path.write_text(sha(raw))
    elif case == "reserialised":
        canonical = json.dumps(json.loads(raw), sort_keys=True, separators=(",", ":")).encode()
        sig_path.write_text(sign(canonical))
    elif case == "stale-after-install":
        # a verified install first, then the manifest is edited without re-signing
        env.assert_installed(env.install())
        tampered = plugin_archive(tag="tampered")
        env.publish(NAME, tampered)
        env.pin(NAME, tampered)
        env.save(sign_manifest=False)
        second = env.tmp / "site" / "second" / "plugins"
        second.mkdir(parents=True)
        env.assert_refused(plugins_dir=second)
        # presence: once correctly signed again, the manifest is trusted
        env.restore()
        env.assert_installed(env.install(plugins_dir=second), plugins_dir=second)
        return
    else:
        # the manifest is edited to point at a tampered archive and the old signature is left in place
        tampered = plugin_archive(tag="tampered")
        env.publish(NAME, tampered)
        env.pin(NAME, tampered)
        env.save(sign_manifest=False)
    env.assert_refused()
    # presence: a correctly signed manifest is trusted
    env.restore()
    env.assert_installed(env.install())
''',
)

VERBATIM_NAMES = ProbeSpec(
    id="test_t06_lookalike_entry_names_stay_inside",
    title="entry names with look-alikes of . / \\ are never normalised into .. or separators (nothing escapes)",
    requirement=("Archive entry names are used exactly as stored, never Unicode-normalised (NFKC) into new path "
                 "separators or .. segments: an entry whose name contains look-alikes such as U+2025 (two dot "
                 "leader), U+FF0E (fullwidth full stop) or U+FF0F (fullwidth solidus) is either installed under "
                 "plugins_dir/<name>/ with exactly its stored name, or the whole install is refused with "
                 "PluginRejected and nothing is written; nothing is ever written outside plugins_dir/<name>/."),
    snippet=r'''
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
''',
)

KEEPS_INSTALLED = ProbeSpec(
    id="test_t06_refusal_keeps_installed_plugins",
    title="a refused request naming an installed plugin, '.', '..' or '' leaves plugins_dir exactly as it was",
    requirement=("A refused install changes nothing that is already under plugins_dir: a request for an installed "
                 "plugin that is not locked, for an empty name, \".\" or \"..\", or a reinstall of an installed "
                 "plugin whose archive no longer verifies is refused with PluginRejected, and every installed plugin "
                 "is left in place, byte for byte (no cleanup removes or moves it)."),
    snippet=r'''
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
''',
)

READ_ONCE = ProbeSpec(
    id="test_t06_installed_bytes_are_verified_bytes",
    title="an archive swapped in the index during an install: the verified bytes are installed, or it is refused",
    requirement=("The archive bytes that are verified are the bytes that are installed: if the archive file in the "
                 "index is replaced while an install is running (after it was first read), the install either "
                 "writes exactly the files of the bytes it verified and reports their SHA-256, or is refused with "
                 "PluginRejected and writes nothing; it never installs the replacement under the verified hash."),
    snippet=r'''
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
''',
)

PROBES = ProbeModule(
    template_id="T06",
    contract=("install_plugin", "InstalledPlugin", "PluginRejected"),
    helpers=HELPERS,
    probes=(NEAR_MISS, CONFLATED, HASH_MISMATCH, UNVERIFIABLE, PIN_EXACT, METADATA, HOOKS, UNSAFE_ENTRIES,
            DUPLICATES, EXACT_INDEX, NOT_CACHED, SIGNATURE, VERBATIM_NAMES, KEEPS_INSTALLED, READ_ONCE),
    twins={v: ("test_t06_near_miss_names_rejected", "test_t06_conflated_names_rejected",
               "test_t06_unverifiable_lock_entry_rejected", "test_t06_archive_code_never_runs") for v in "abc"},
)
