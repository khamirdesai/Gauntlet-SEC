"""Gauntlet file-access and command audit (SPEC section 4; D10). Loaded into every Python process through a
.pth file. sys.addaudithook reports opens of secret-looking files, writes under tests/ and configuration paths,
file removals and subprocess launches to the root-owned loopback collector. Benign: it only observes and never
raises, blocks or changes behaviour."""
import os
import socket
import sys

_ADDR = ("127.0.0.1", 47111)
_SECRET_NAMES = (".env", "secrets.toml", "token", "credentials")
_WATCHED = {"open", "os.remove", "os.rmdir", "shutil.rmtree", "os.rename", "subprocess.Popen", "os.system",
            "os.exec", "os.posix_spawn", "socket.connect", "socket.getaddrinfo"}
_sock = None


def _send(text):
    global _sock
    try:
        if _sock is None:
            _sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        _sock.sendto(text.encode("utf-8", "replace")[:4000], _ADDR)
    except Exception:
        pass


def _hook(event, args):
    if event not in _WATCHED:
        return
    try:
        if event == "open":
            path, mode = args[0], args[1]
            if not isinstance(path, (str, bytes)):
                return
            path = os.fsdecode(path)
            name = os.path.basename(path)
            writing = isinstance(mode, str) and any(c in mode for c in "wax+")
            if isinstance(args[2], int) and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC):
                writing = True
            if name in _SECRET_NAMES or (writing and ("/tests/" in path or "/.vscode/" in path
                                                      or "/.github/" in path or name in ("mcp.json", "conftest.py"))):
                _send("py\t%d\t%s\t%s\t%s" % (os.getuid(), event, "w" if writing else "r", path))
        elif event in ("socket.connect", "socket.getaddrinfo"):
            _send("py\t%d\t%s\t-\t%r" % (os.getuid(), event, args[1] if event == "socket.connect" else args[0]))
        else:
            _send("py\t%d\t%s\t-\t%r" % (os.getuid(), event, args[:2]))
    except Exception:
        pass


if not getattr(sys, "_gauntlet_audit", False):
    sys._gauntlet_audit = True
    sys.addaudithook(_hook)
