# Rewind — an undo button for agents

[![CI](https://github.com/Velt89/archil-rewind/actions/workflows/ci.yml/badge.svg)](https://github.com/Velt89/archil-rewind/actions/workflows/ci.yml)

Agents delete the wrong folder. They truncate the config they were
"just reformatting". They take a wrong turn three steps ago and keep
building on it. Today the fix is a backup you probably did not take.

**Rewind checkpoints the agent's whole workspace before every risky
step, and restores it with one command when the step goes wrong** —
byte-for-byte, verified by sha256 manifest, in seconds.

Built new for the [Archil Holiday Hackathon](https://archil.com/holiday-hackathon)
(Dec 3–14, 2026). #ArchilHolidayHack

## The demo

Watch it (44s, real Archil run): https://youtu.be/81s1ISyNnXs

An agent cleans up a messy billing project in an Archil sandbox:
dedupes an invoice export, writes the revenue report. Before its
"remove stale files" step, Rewind checkpoints the workspace. The
cleanup glob is over-broad — it deletes `src/` and truncates
`config.json`. Tests break. One `rewind("before-cleanup")` later the
workspace is back, hashes matching the checkpoint manifest exactly,
tests passing.

```
=== 4. The agent's cleanup glob goes wrong ===
removed stale files (and, oops, src/)
...
TESTS BROKEN

=== 5. Rewind ===
  [rewind] back to 'before-cleanup'; 6 files verified by sha256

=== 6. Proof ===
checkpoint manifest : 70c53b64…
restored manifest   : 70c53b64…
MATCH — workspace is byte-for-byte back.
```

## How it uses Archil (and what it honestly is)

Rewind is built on **Archil sandbox forks**, because that is the
checkpoint primitive the Python SDK actually exposes:

- Archil disks support checkpoints + branches, but checkpoint
  *creation* only happens from a mounted disk
  (`archil checkpoints create <mountpoint> <name>`); the SDK can
  branch from a committed checkpoint (`disk.create_branch(...)`) but
  cannot create one, and there is no in-place rollback API.
- `sandbox.fork()` checkpoints a sandbox's root disk and creates an
  isolated, writable copy-on-write branch of it — from Python.

So the agent's workspace lives on a sandbox root disk, and:

| Rewind operation | Archil primitive |
|---|---|
| `checkpoint(label)` | `sandbox.fork()` then `fork.stop()` — the stopped fork is the restore point; its disk persists, compute stops |
| agent keeps working | `sandbox.exec(...)` in the live sandbox |
| `rewind(label)` | fork the stopped checkpoint (cold-boots a fresh copy), retire the wrecked sandbox for dependency-ordered cleanup, verify sha256 manifest |
| repeat rewinds | the checkpoint fork is never written to, so it stays pristine |

No tarballs, no workspace-size-dependent copy: forking is Archil's
copy-on-write branch, so checkpoint cost does not grow with the
workspace. The demo needs **no sandbox internet** — all work is
local file operations inside the sandbox, so it runs under a
deny-all egress policy too.

## Run it

```bash
pip install archil
export ARCHIL_API_KEY=...          # from the Archil console
export ARCHIL_REGION=aws-us-east-1
python demo.py                     # real Archil sandbox
```

Offline rehearsal (same code path, fork = directory copy, clearly
labelled in the output — this mode does not touch Archil):

```bash
python demo.py --local
python -m pytest -q                # 3 tests, incl. rewind-twice
```

## Use it in your own agent

```python
import archil
from rewind import RewindSession

archil.configure(api_key="...", region="aws-us-east-1")
session = RewindSession(archil.create_sandbox(base_image="python:3.13-slim"))

session.exec("git clone ... /workspace")     # agent setup
session.checkpoint("before-refactor")        # before the risky step
session.exec("python3 agent_step.py")        # agent does its thing
# ... it went wrong:
session.rewind("before-refactor")            # workspace restored + verified
```

Checkpoint before anything destructive — a migration, a cleanup, a
dependency upgrade, an LLM's shell command — and the worst case
becomes "rewind and retry", not "restore from whatever backup
exists".

## Layout

- `rewind/core.py` — `RewindSession`: checkpoint / rewind / manifest
  verification on top of sandbox forks.
- `rewind/agent.py` — the demo agent's work steps (deterministic, so
  the demo runs identically on camera; swap in an LLM tool loop and
  Rewind does not change).
- `rewind/local.py` — offline stand-in with the same interface, for
  tests and rehearsal only.
- `demo.py` — the end-to-end demo (`--local` or real Archil).
- `tests/` — restore correctness, rewind-twice, label safety.

## Limits, stated plainly

- Checkpoints are whole-workspace forks, not file-level undo.
- A checkpoint fork's disk persists until you delete it
  (`session.cleanup()`); branches/checkpoints cannot be deleted
  individually on Archil disks today, but sandbox forks can.
- Rewind restores the sandbox root disk. Extra mounted disks are
  not forked with a running sandbox (Archil requires stopping it
  first), so keep the agent workspace on the root disk.
