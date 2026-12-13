import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rewind import agent
from rewind.core import RewindSession
from rewind.local import LocalSandbox


def make_session():
    return RewindSession(LocalSandbox(name="test"))


def test_rewind_restores_byte_for_byte():
    s = make_session()
    try:
        agent.seed(s)
        agent.run_cleanup(s)
        cp = s.checkpoint("before-cleanup")
        agent.run_mistake(s)
        assert s.manifest() != cp.manifest
        assert "src/app.py" not in s.manifest()
        s.rewind("before-cleanup")
        assert s.manifest() == cp.manifest
        assert "tests pass" in agent.tree(s)
    finally:
        s.cleanup()


def test_rewind_twice_to_same_checkpoint():
    s = make_session()
    try:
        agent.seed(s)
        cp = s.checkpoint("v1")
        s.exec("rm -rf /workspace/src")
        s.rewind("v1")
        assert s.manifest() == cp.manifest
        s.exec("echo junk > /workspace/junk.txt")
        s.rewind("v1")  # checkpoint stayed pristine
        assert s.manifest() == cp.manifest
        assert "junk.txt" not in s.manifest()
    finally:
        s.cleanup()


def test_duplicate_checkpoint_label_rejected():
    s = make_session()
    try:
        agent.seed(s)
        s.checkpoint("v1")
        try:
            s.checkpoint("v1")
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
    finally:
        s.cleanup()
