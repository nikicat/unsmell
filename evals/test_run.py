#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic", "pyyaml"]
# ///
"""Checks run.py's diffing and round tagging on scratch repos. Run: evals/test_run.py"""

import tempfile
from pathlib import Path

from run import CACHE, Delta, RunDir, git, init_repo, rev_parse, snapshot


def test_reversal(root: Path) -> None:
    repo = init_repo(root / "edit")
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
    assert Delta.between(repo, t2, snapshot(repo)) == Delta()
    assert git(repo, "status", "--porcelain") == "?? a.py\n", "snapshot must not stage"


def test_delete_then_restore(root: Path) -> None:
    repo = init_repo(root / "delete")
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
    repo = init_repo(run.repo)
    git(repo, "commit", "-q", "--allow-empty", "-m", "base")
    head = rev_parse(repo, "HEAD")
    first, second = run.round(1), run.round(2)
    first.tag(rev_parse(repo, "HEAD^{tree}"))
    assert rev_parse(repo, first.branch) == head, "a committed round is HEAD itself"
    (repo / "a.py").write_text("x = 1\n")
    second.tag(snapshot(repo))
    assert rev_parse(repo, f"{second.ref}^") == head, "an uncommitted round sits on HEAD"
    assert rev_parse(repo, second.branch) == rev_parse(repo, second.ref)


if __name__ == "__main__":
    CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE) as root:
        test_reversal(Path(root))
        test_delete_then_restore(Path(root))
        test_tag(Path(root))
    print("ok")
