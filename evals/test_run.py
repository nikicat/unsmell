#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic", "pyyaml"]
# ///
"""Checks the round diffing of run.py on a scratch repo. Run: evals/test_run.py"""

import tempfile
from pathlib import Path

from run import CACHE, Delta, RunDir, git, snapshot


def new_repo(path: Path) -> Path:
    path.mkdir()
    git(path, "init", "-q")
    return path


def test_reversal(root: Path) -> None:
    repo = new_repo(root / "edit")
    f = repo / "a.py"
    f.write_text("x = compute_once()\n")
    t0 = snapshot(repo)
    f.write_text("x = compute_twice()\n")
    t1 = snapshot(repo)
    f.write_text("x = compute_once()\n")
    t2 = snapshot(repo)
    first, second = Delta.between(repo, t0, t1), Delta.between(repo, t1, t2)
    assert first.reversals([]) == 0
    assert second.reversals([first]) == 1, second
    assert second.rework([first]) == 1, second
    assert Delta.between(repo, t2, snapshot(repo)).empty()
    assert git(repo, "status", "--porcelain") == "?? a.py\n", "snapshot must not stage"


def test_delete_then_restore(root: Path) -> None:
    repo = new_repo(root / "delete")
    f = repo / "a.py"
    f.write_text("x = compute_once()\n")
    t0 = snapshot(repo)
    f.unlink()
    t1 = snapshot(repo)
    f.write_text("x = compute_once()\n")
    t2 = snapshot(repo)
    first, second = Delta.between(repo, t0, t1), Delta.between(repo, t1, t2)
    assert second.reversals([first]) == 1, second


def test_tag(root: Path) -> None:
    run = RunDir(root / "tag")
    run.path.mkdir()
    repo = new_repo(run.repo)
    git(repo, "config", "user.name", "t")
    git(repo, "config", "user.email", "t@t")
    git(repo, "config", "commit.gpgsign", "false")
    git(repo, "commit", "-q", "--allow-empty", "-m", "base")
    head = git(repo, "rev-parse", "HEAD").strip()
    run.round(1).tag(git(repo, "rev-parse", "HEAD^{tree}").strip())
    assert git(repo, "rev-parse", "round-1").strip() == head, "a committed round is HEAD itself"
    (repo / "a.py").write_text("x = 1\n")
    run.round(2).tag(snapshot(repo))
    assert git(repo, "rev-parse", "refs/rounds/2^").strip() == head, "an uncommitted round sits on HEAD"
    assert git(repo, "rev-parse", "round-2").strip() == git(repo, "rev-parse", "refs/rounds/2").strip()


if __name__ == "__main__":
    CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE) as root:
        test_reversal(Path(root))
        test_delete_then_restore(Path(root))
        test_tag(Path(root))
    print("ok")
