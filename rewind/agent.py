"""The demo agent: real cleanup work, then a real destructive mistake.

Deterministic on purpose — the demo must run identically on camera
and needs no LLM key or sandbox internet. Swap `run_cleanup` for an
LLM tool loop and Rewind does not change: checkpoint before the
risky step, rewind when it goes wrong.
"""
from __future__ import annotations

import shlex

from .core import RewindSession

SEED_SCRIPT = r"""
import csv, json, os
root = "/workspace"
os.makedirs(f"{root}/src", exist_ok=True)
os.makedirs(f"{root}/data", exist_ok=True)
os.makedirs(f"{root}/notes", exist_ok=True)
open(f"{root}/src/app.py", "w").write(
    "def total(rows):\n    return sum(r['amount'] for r in rows)\n")
open(f"{root}/src/test_app.py", "w").write(
    "from app import total\n"
    "assert total([{'amount': 2}, {'amount': 3}]) == 5\n"
    "print('tests pass')\n")
open(f"{root}/config.json", "w").write(json.dumps(
    {"service": "billing", "region": "us-east-1", "retries": 3}, indent=2))
rows = [("2026-12-01", "acme", 120), ("2026-12-01", "acme", 120),
        ("2026-12-02", "globex", 75), ("2026-12-03", "initech", 40),
        ("2026-12-03", "initech", 40)]
with open(f"{root}/data/invoices.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["date", "customer", "amount"]); w.writerows(rows)
open(f"{root}/notes/todo.txt", "w").write("dedupe invoices\nwrite report\n")
open(f"{root}/notes/scratch.tmp", "w").write("junk\n")
print("seeded messy project")
"""

CLEANUP_SCRIPT = r"""
import csv, json, os
root = "/workspace"
# 1. Dedupe the invoice export.
with open(f"{root}/data/invoices.csv") as f:
    rows = list(csv.reader(f))
header, seen, clean = rows[0], set(), []
for r in rows[1:]:
    if tuple(r) not in seen:
        seen.add(tuple(r)); clean.append(r)
with open(f"{root}/data/invoices.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(header); w.writerows(clean)
# 2. Write the revenue report the todo asked for.
total = sum(int(r[2]) for r in clean)
open(f"{root}/notes/report.md", "w").write(
    f"# Revenue report\n\n{len(clean)} invoices, total ${total}.\n")
os.remove(f"{root}/notes/scratch.tmp")
print(f"cleaned: {len(rows)-1} -> {len(clean)} invoices, total ${total}")
"""

# The mistake: an over-broad cleanup glob. It deletes the source tree
# and truncates the config — exactly the kind of step agents get wrong.
MISTAKE_SCRIPT = r"""
import glob, os, shutil
for path in glob.glob("/workspace/s*"):      # meant: scratch files
    shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
open("/workspace/config.json", "w").write("")  # truncated mid-rewrite
print("removed stale files (and, oops, src/)")
"""


def _run(session: RewindSession, script: str) -> str:
    result = session.exec(f"python3 -c {shlex.quote(script)}")
    return result.stdout.strip()


def seed(session: RewindSession) -> None:
    print(_run(session, SEED_SCRIPT))


def run_cleanup(session: RewindSession) -> None:
    print(_run(session, CLEANUP_SCRIPT))


def run_mistake(session: RewindSession) -> None:
    print(_run(session, MISTAKE_SCRIPT))


def tree(session: RewindSession) -> str:
    result = session.exec(
        "cd /workspace && find . -type f | sort && echo --- && "
        "PYTHONDONTWRITEBYTECODE=1 python3 src/test_app.py 2>&1 || echo 'TESTS BROKEN'"
    )
    return result.stdout.strip()
