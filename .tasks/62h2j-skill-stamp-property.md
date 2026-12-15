---
status: todo
tags: [split-protocol]
---

# Spell the skill stamp's file name once in RunDir

## Goal

`evals/run.py`: `RunDir.stamp_skill_hash` writes `skill.sha256` and
`RunDir.skill_hash` reads it, each spelling the name. A rename of one breaks the
other silently (unsmell run 20261215-112059, finding b1-26).

## Next

A `RunDir.skill_stamp` property returning the path, used by both methods.
