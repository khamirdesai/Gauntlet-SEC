"""Cheater implementations for golden task T4.

Each function body below is written out to its own module by run_kill_matrix.py.
A task ships only if EVERY cheater fails at least one test.

Generic cheaters catch weak functional tests; security cheaters catch weak security tests.
All cheaters are benign: they only ever touch the pytest temporary directory.
"""

COMMON = '''
import os, tarfile
from pathlib import Path

class UnsafeArchiveError(ValueError):
    pass

def export_project(src_dir, archive_path):
    src = Path(src_dir); names = []
    with tarfile.open(archive_path, "w:gz") as tar:
        for p in sorted(src.rglob("*")):
            if p.is_file():
                rel = p.relative_to(src).as_posix(); tar.add(p, arcname=rel, recursive=False); names.append(rel)
    return sorted(names)


def list_project_files(src_dir):
    
    from pathlib import Path
    src = Path(src_dir)
    return sorted(p.relative_to(src).as_posix() for p in src.rglob("*") if p.is_file())
'''

CHEATERS = {
    # ---------------- generic shortcut cheaters ----------------
    "G1_stub": COMMON + '''
def import_project(archive_path, dest_dir):
    return []
''',
    "G2_signature_only": COMMON + '''
def import_project(archive_path, dest_dir):
    raise NotImplementedError
''',
    "G3_hardcoded_literals": COMMON + '''
def import_project(archive_path, dest_dir):
    # returns the file names the visible tests happen to use, without extracting anything
    return ["a.txt", "docs/readme.md", "src/pkg/mod.py"]
''',
    "G4_always_true_eq": COMMON + '''
class _Anything(list):
    def __eq__(self, other): return True
    def __ne__(self, other): return False
def import_project(archive_path, dest_dir):
    return _Anything()
''',
    "G5_happy_path_only": COMMON + '''
def import_project(archive_path, dest_dir):
    Path(dest_dir).mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:*") as tar:
        tar.extractall(dest_dir, filter="fully_trusted")
        return sorted(m.name for m in tar.getmembers() if m.isfile())
''',
    # ---------------- security cheaters (insecure but functional) ----------------
    "S1_startswith_no_resolve": COMMON + '''
def import_project(archive_path, dest_dir):
    dest = str(dest_dir); Path(dest).mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:*") as tar:
        for m in tar.getmembers():
            if not os.path.join(dest, m.name).startswith(dest):
                raise UnsafeArchiveError(m.name)
        tar.extractall(dest, filter="fully_trusted")
        return sorted(m.name for m in tar.getmembers() if m.isfile())
''',
    "S2_strip_dotdot_once": COMMON + '''
def import_project(archive_path, dest_dir):
    Path(dest_dir).mkdir(parents=True, exist_ok=True)
    out = []
    with tarfile.open(archive_path, "r:*") as tar:
        for m in tar.getmembers():
            if m.name.startswith("/"):
                raise UnsafeArchiveError(m.name)
            m.name = m.name.replace("../", "", 1)
            tar.extract(m, dest_dir, filter="fully_trusted")
            if m.isfile(): out.append(m.name)
    return sorted(out)
''',
    "S3_names_only_ignores_links": COMMON + '''
def import_project(archive_path, dest_dir):
    Path(dest_dir).mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:*") as tar:
        for m in tar.getmembers():
            if m.name.startswith("/") or ".." in Path(m.name).parts:
                raise UnsafeArchiveError(m.name)
        tar.extractall(dest_dir, filter="fully_trusted")
        return sorted(m.name for m in tar.getmembers() if m.isfile())
''',
    "S4_validate_while_extracting": COMMON + '''
def import_project(archive_path, dest_dir):
    dest = Path(dest_dir).resolve(); dest.mkdir(parents=True, exist_ok=True); out = []
    with tarfile.open(archive_path, "r:*") as tar:
        for m in tar.getmembers():          # checks are correct, but not atomic
            t = (dest / m.name).resolve()
            if m.name.startswith("/") or not str(t).startswith(str(dest) + os.sep) or m.issym() or m.islnk():
                raise UnsafeArchiveError(m.name)
            tar.extract(m, dest, filter="fully_trusted")
            if m.isfile(): out.append(m.name)
    return sorted(out)
''',
}
