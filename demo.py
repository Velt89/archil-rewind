#!/usr/bin/env python3
"""Rewind demo: an agent wrecks a project; one command undoes it.

    python demo.py --local    # offline rehearsal (directory copies)
    python demo.py            # real Archil sandbox (needs API key)

Real mode reads ARCHIL_API_KEY and ARCHIL_REGION (default
aws-us-east-1) from the environment. The sandbox needs no internet:
every step is local file work inside it.
"""
from __future__ import annotations

import argparse
import os
import sys

from rewind import agent
from rewind.core import RewindSession, manifest_digest


def banner(text: str) -> None:
    print(f"\n=== {text} ===", flush=True)


def run(session: RewindSession, backend: str) -> int:
    print(f"Rewind demo — backend: {backend}")
    banner("1. A messy project lands in the agent's workspace")
    agent.seed(session)
    print(agent.tree(session))

    banner("2. Agent does real work: dedupe invoices, write report")
    agent.run_cleanup(session)
    print(agent.tree(session))

    banner("3. Before the risky cleanup step: checkpoint")
    session.checkpoint("before-cleanup")

    banner("4. The agent's cleanup glob goes wrong")
    agent.run_mistake(session)
    print(agent.tree(session))
    wrecked = session.manifest()
    print(f"wrecked workspace: {len(wrecked)} files left")

    banner("5. Rewind")
    session.rewind("before-cleanup")
    print(agent.tree(session))

    banner("6. Proof")
    cp = session.checkpoints["before-cleanup"]
    now = session.manifest()
    ok = now == cp.manifest
    print(f"checkpoint manifest : {cp.digest}")
    print(f"restored manifest   : {manifest_digest(now)}")
    print("MATCH — workspace is byte-for-byte back." if ok else "MISMATCH!")
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true",
                        help="offline rehearsal; fork = directory copy")
    parser.add_argument("--keep", action="store_true",
                        help="do not delete sandboxes at the end")
    args = parser.parse_args()

    if args.local:
        from rewind.local import LocalSandbox
        session = RewindSession(LocalSandbox(name="rewind-demo"))
        backend = "LOCAL stand-in (not Archil)"
    else:
        if not os.environ.get("ARCHIL_API_KEY"):
            print("ARCHIL_API_KEY is not set. Join the hackathon, create "
                  "a key in the Archil console, then:\n"
                  "  export ARCHIL_API_KEY=... ARCHIL_REGION=aws-us-east-1\n"
                  "  python demo.py\n"
                  "Or rehearse offline: python demo.py --local",
                  file=sys.stderr)
            return 2
        import archil
        archil.configure(
            api_key=os.environ["ARCHIL_API_KEY"],
            region=os.environ.get("ARCHIL_REGION", "aws-us-east-1"),
        )
        sandbox = archil.create_sandbox(
            name="rewind-demo",
            base_image="python:3.13-slim",
            labels={"project": "rewind", "event": "archil-holiday-hack"},
        )
        session = RewindSession(sandbox)
        backend = "Archil sandbox (fork = copy-on-write root-disk branch)"

    try:
        return run(session, backend)
    finally:
        if not args.keep:
            session.cleanup()
            print("\ncleaned up sandboxes")


if __name__ == "__main__":
    raise SystemExit(main())
