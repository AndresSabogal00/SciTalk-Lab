"""Locate the Ollama binary and start the server automatically when possible,
so most users never have to open a terminal."""

import os
import shutil
import subprocess
import sys


def find_ollama() -> str | None:
    path = shutil.which("ollama")
    if path:
        return path
    if sys.platform == "darwin":
        candidates = [
            "/opt/homebrew/bin/ollama",
            "/usr/local/bin/ollama",
            "/Applications/Ollama.app/Contents/Resources/ollama",
        ]
    elif sys.platform == "win32":
        candidates = [
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe"),
            os.path.expandvars(r"%ProgramFiles%\Ollama\ollama.exe"),
        ]
    else:
        candidates = ["/usr/local/bin/ollama", "/usr/bin/ollama"]
    for c in candidates:
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def try_start_server() -> bool:
    """Spawn `ollama serve` detached from this process. Returns True if a
    process was spawned (the caller should re-check the port after ~3 s).
    Harmless if a server is already up: the duplicate fails to bind and exits."""
    exe = find_ollama()
    if not exe:
        return False
    kwargs: dict = {
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "stdin": subprocess.DEVNULL,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = (
            subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
        )
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen([exe, "serve"], **kwargs)
        return True
    except OSError:
        return False
