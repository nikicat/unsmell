---
status: todo
tags: [missing-receiver]
---

# Give the eval harness's git calls a GitRepo receiver

## Goal

In `evals/run.py`, `git`, `snapshot`, `changed_lines`, `Delta.between`,
`commit_base`, `Fixture.materialize` and the new helpers all take the same
`repo: Path` as their first parameter, and `evals/test_run.py` threads it the
same way. The repo is context, not the input being worked on: the functions want
to be methods of one type (unsmell run 20261215-112059, finding b1-25).

## Next

A `GitRepo(path)` class with `git`, `snapshot`, `rev_parse`, `head_holds` and
`diff` methods. `RunDir.repo` returns it, and each caller builds it once.
