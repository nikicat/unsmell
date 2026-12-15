#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic", "pyyaml"]
# ///
"""Checks run.py's diffing, round tagging and reply reading, on scratch repos. Run: evals/test_run.py"""

import json
import tempfile
from pathlib import Path

from run import CACHE, Delta, Rechecks, Reply, RunDir, git, init_repo, rev_parse, snapshot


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


def test_rechecks_at_cap(root: Path) -> None:
    rnd = RunDir(root / "cap").round(1)
    older, latest = rnd.record / "20261215-000000", rnd.record / "20261215-010000"
    for skill_run, last in [(older, 1), (latest, 3)]:
        (skill_run / "findings").mkdir(parents=True)
        for n in range(1, last + 1):
            (skill_run / "findings" / f"recheck-{n}.yaml").write_text("findings: []\n")
    (older / "decisions.yaml").write_text("[]\n")
    # The cap planned r3-1 and r3-2, which the re-check would fix; r3-3 is planned by its own proposal.
    (latest / "findings" / "recheck-3.yaml").write_text(
        "findings:\n"
        "  - {id: r3-1, decision: FIX}\n"
        "  - {id: r3-2, decision: ASK}\n"
        "  - {id: r3-3, decision: PLAN}\n"
        "  - {id: r3-4, decision: FIX}\n"
    )
    (latest / "decisions.yaml").write_text(
        "- {id: r3-1, decision: PLAN}\n- {id: r3-2, decision: PLAN}\n- {id: r3-4, decision: DISCARD}\n"
    )
    assert rnd.rechecks() == Rechecks(made=3, would_change=2), rnd.rechecks()


def test_reply_turns() -> None:
    """A background task that ends after the answer adds a turn; the report in the first turn is kept."""
    events: list[dict[str, object]] = [
        {"type": "system", "subtype": "init"},
        {"type": "result", "result": "the report", "total_cost_usd": 9.0},
        {"type": "assistant", "message": {"content": []}},
        {"type": "result", "result": "stopped the timer", "total_cost_usd": 9.1},
    ]
    reply = Reply.read("\n".join(map(json.dumps, events)))
    assert reply.turns == ("the report", "stopped the timer"), reply
    assert (reply.result, reply.cost_usd) == ("stopped the timer", 9.1), reply
    old = Reply.read(json.dumps({"type": "result", "result": "one turn", "total_cost_usd": 1.0}))
    assert old.text == "one turn", old


if __name__ == "__main__":
    CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE) as root:
        test_reversal(Path(root))
        test_delete_then_restore(Path(root))
        test_tag(Path(root))
        test_rechecks_at_cap(Path(root))
    test_reply_turns()
    print("ok")
