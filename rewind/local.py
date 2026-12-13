"""A local stand-in with the same interface as archil.Sandbox.

Used ONLY for offline tests and for rehearsing the demo script
without an API key. `fork()` here is a directory copy; on Archil it
is a copy-on-write branch of the sandbox root disk. The demo prints
which backend is running — local mode never claims to be Archil.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass
class LocalResult:
    stdout: str
    stderr: str
    exit_code: int


class LocalSandbox:
    """Maps the sandbox root to a temp dir; /workspace lives inside it."""

    def __init__(self, name: str = "local", root: Path | None = None):
        self.name = name
        self.root = root or Path(tempfile.mkdtemp(prefix="rewind-local-"))
        (self.root / "workspace").mkdir(parents=True, exist_ok=True)
        self.stopped = False
        self.deleted = False

    def _translate(self, command: str) -> str:
        return command.replace("/workspace", str(self.root / "workspace"))

    def exec(self, command: str, **kwargs) -> LocalResult:
        if self.deleted:
            raise RuntimeError("sandbox deleted")
        proc = subprocess.run(
            ["bash", "-c", self._translate(command)],
            capture_output=True, text=True, timeout=60,
        )
        return LocalResult(proc.stdout, proc.stderr, proc.returncode)

    def fork(self, *, name: str | None = None, **kwargs) -> "LocalSandbox":
        new_root = Path(tempfile.mkdtemp(prefix="rewind-local-fork-"))
        shutil.rmtree(new_root)
        shutil.copytree(self.root, new_root)
        return LocalSandbox(name=name or "fork", root=new_root)

    def stop(self) -> None:
        self.stopped = True

    def start(self, **kwargs) -> None:
        self.stopped = False

    def delete(self) -> None:
        self.deleted = True
        shutil.rmtree(self.root, ignore_errors=True)
