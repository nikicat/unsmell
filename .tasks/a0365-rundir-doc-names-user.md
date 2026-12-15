---
status: todo
tags: [restated-code, leaked-reference]
---

# Drop the consumer from RunDir's doc

## Goal

`evals/run.py`: `RunDir`'s doc names its consumer, `changes.py extract`. That
module imports `run.py`, so the doc points up the import graph and goes stale
when the consumer changes (unsmell run 20261215-112059, finding b1-27).

## Next

Make the doc say what the type is, e.g. "The directory of one eval run.", or
delete it.
