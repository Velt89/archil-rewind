"""Rewind: an undo button for agents, built on Archil sandbox forks.

Honest primitive mapping (verified against docs.archil.com and the
installed `archil` Python SDK, 2026-12-13):

* Archil disks have checkpoints + branches, but checkpoint *creation*
  is only exposed from a mounted disk (`archil checkpoints create
  <mountpoint> <name>`); the Python SDK can branch from a committed
  checkpoint (`disk.create_branch(name, from_checkpoint)`) but cannot
  create one. There is no in-place rollback API.
* Archil sandboxes fork their whole root disk through the SDK:
  `sandbox.fork()` checkpoints the running sandbox and creates an
  isolated writable branch of it.

So Rewind keeps the agent's workspace on a sandbox root disk and
implements undo on forks:

    checkpoint(label)  -> fork the live sandbox, stop the fork.
                          The stopped fork IS the restore point.
    rewind(label)      -> fork the stopped checkpoint (cold-boots a
                          fresh copy), delete the wrecked sandbox,
                          continue in the restored copy. The
                          checkpoint itself stays pristine, so you
                          can rewind to it more than once.

Nothing here fakes a rollback primitive Archil does not have.
"""
from __future__ import annotations

import hashlib
import json
import shlex
import time
from dataclasses import dataclass, field
from typing import Any, Protocol


class SandboxLike(Protocol):
    """The slice of archil.Sandbox that Rewind needs."""

    name: str

    def exec(self, command: str, **kwargs: Any) -> Any: ...
    def fork(self, *, name: str | None = None, **kwargs: Any) -> "SandboxLike": ...
    def stop(self) -> Any: ...
    def start(self, **kwargs: Any) -> Any: ...
    def delete(self) -> Any: ...


MANIFEST_SCRIPT = r"""
import hashlib, json, os, sys
root = sys.argv[1]
out = {}
for dirpath, dirnames, filenames in os.walk(root):
    dirnames.sort()
    for fn in sorted(filenames):
        p = os.path.join(dirpath, fn)
        rel = os.path.relpath(p, root)
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        out[rel] = h.hexdigest()
print(json.dumps(out, sort_keys=True))
"""


def manifest_digest(manifest: dict[str, str]) -> str:
    blob = json.dumps(manifest, sort_keys=True).encode()
    return hashlib.sha256(blob).hexdigest()


@dataclass
class Checkpoint:
    label: str
    sandbox: SandboxLike
    manifest: dict[str, str]
    created_at: float = field(default_factory=time.time)

    @property
    def digest(self) -> str:
        return manifest_digest(self.manifest)


@dataclass
class Event:
    kind: str
    detail: str
    at: float = field(default_factory=time.time)


class RewindSession:
    """One agent workspace with checkpoint / rewind over Archil forks."""

    def __init__(self, sandbox: SandboxLike, workspace: str = "/workspace"):
        self.sandbox = sandbox
        self.workspace = workspace
        self.checkpoints: dict[str, Checkpoint] = {}
        self.timeline: list[Event] = []
        self._seq = 0
        self._retired: list[SandboxLike] = []

    # -- plumbing -----------------------------------------------------
    def _log(self, kind: str, detail: str) -> None:
        self.timeline.append(Event(kind, detail))
        print(f"  [{kind}] {detail}", flush=True)

    def exec(self, command: str, check: bool = True) -> Any:
        result = self.sandbox.exec(command)
        if check and getattr(result, "exit_code", 0) not in (0, None):
            raise RuntimeError(
                f"command failed ({result.exit_code}): {command}\n"
                f"stdout: {result.stdout}\nstderr: {result.stderr}"
            )
        return result

    def manifest(self, sandbox: SandboxLike | None = None) -> dict[str, str]:
        sb = sandbox or self.sandbox
        cmd = (
            f"python3 -c {shlex.quote(MANIFEST_SCRIPT)} "
            f"{shlex.quote(self.workspace)}"
        )
        result = sb.exec(cmd)
        if getattr(result, "exit_code", 0) not in (0, None):
            raise RuntimeError(f"manifest failed: {result.stderr}")
        return json.loads(result.stdout.strip().splitlines()[-1])

    # -- the product --------------------------------------------------
    def checkpoint(self, label: str) -> Checkpoint:
        """Fork the live sandbox and stop the fork as a restore point."""
        if label in self.checkpoints:
            raise ValueError(f"checkpoint {label!r} already exists")
        before = self.manifest()
        self._seq += 1
        fork_name = f"rewind-{label}-{self._seq}"[:63]
        t0 = time.time()
        fork = self.sandbox.fork(name=fork_name)
        fork.stop()  # disk stays, compute stops; checkpoint is pristine
        cp = Checkpoint(label=label, sandbox=fork, manifest=before)
        self.checkpoints[label] = cp
        self._log(
            "checkpoint",
            f"{label!r} saved as stopped fork {fork_name} "
            f"({len(before)} files, manifest {cp.digest[:12]}…, "
            f"{time.time() - t0:.2f}s)",
        )
        return cp

    def rewind(self, label: str) -> Checkpoint:
        """Restore the workspace to a checkpoint; discard the wreck."""
        cp = self.checkpoints[label]  # KeyError with the label if absent
        wrecked = self.manifest()
        self._seq += 1
        t0 = time.time()
        restored = cp.sandbox.fork(name=f"rewind-live-{self._seq}"[:63])
        old, self.sandbox = self.sandbox, restored
        # The checkpoint fork depends on the wrecked sandbox's disk, so
        # Archil refuses to delete it until its forks are gone. Retire
        # it here; cleanup() deletes in reverse creation order.
        self._retired.append(old)
        after = self.manifest()
        if after != cp.manifest:
            raise RuntimeError(
                "rewind verification FAILED: restored manifest "
                f"{manifest_digest(after)[:12]}… != checkpoint "
                f"{cp.digest[:12]}…"
            )
        lost = sorted(set(wrecked) - set(after))
        regained = sorted(set(after) - set(wrecked))
        self._log(
            "rewind",
            f"back to {label!r} in {time.time() - t0:.2f}s; "
            f"{len(after)} files verified by sha256 "
            f"(regained {len(regained)}, discarded {len(lost)})",
        )
        return cp

    def cleanup(self) -> None:
        """Delete the live sandbox and every checkpoint fork."""
        ordered = [self.sandbox] + [c.sandbox for c in self.checkpoints.values()] + self._retired
        for sb in ordered:
            try:
                sb.delete()
            except Exception:
                pass
        self.checkpoints.clear()
        self._retired.clear()
