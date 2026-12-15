#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic", "pyyaml"]
# ///
"""Runs unsmell once on each fixture and reports whether its own re-checks reached a fixed point.

See evals/README.md for the fixture format and how a run is isolated.
"""

import argparse
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Iterable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated, ClassVar, NamedTuple, Self

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    DirectoryPath,
    Discriminator,
    Field,
    Tag,
    TypeAdapter,
    ValidationError,
    computed_field,
)

SKILL_REPO = Path(__file__).resolve().parent.parent
SKILL_MD = SKILL_REPO / "skills" / "unsmell" / "SKILL.md"
CACHE = Path.home() / ".cache" / "unsmell-eval"
CONFIG = CACHE / "config"
BASE_BRANCH = "main"  # holds the fixture's base in the run's repo


class Decision(StrEnum):
    """The bucket that the skill's triage puts a finding in (SKILL.md §5)."""

    FIX = "FIX"
    ASK = "ASK"
    KEEP = "KEEP"
    PLAN = "PLAN"
    SKIP = "SKIP"
    DISCARD = "DISCARD"

    @property
    def edits_code(self) -> bool:
        """True if the decision edits the code, as KEEP does with its comment. False otherwise."""
        return self in {Decision.FIX, Decision.ASK, Decision.KEEP}


# The skill run stops after this many re-checks and plans every finding still open (SKILL.md §3.0, step 7).
RECHECK_CAP = 3
ALLOWED = [
    "Read",
    "Edit",
    "Write",
    "Glob",
    "Grep",
    "Agent",
    "TodoWrite",
    *(
        f"Bash({cmd}:*)"
        for cmd in [
            "git",
            "grep",
            "rg",
            "sed",
            "awk",
            "cat",
            "head",
            "tail",
            "wc",
            "ls",
            "find",
            "sort",
            "diff",
            "python",
            "python3",
            "uv",
        ]
    ),
]


def git(repo: Path, *args: str, env: Mapping[str, str] | None = None) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, text=True, capture_output=True, env=env).stdout


def rev_parse(repo: Path, rev: str) -> str:
    """Returns the object name that rev names in repo."""
    return git(repo, "rev-parse", rev).strip()


def head_holds(repo: Path, tree: str) -> bool:
    """Checks whether HEAD's tree is tree."""
    return rev_parse(repo, "HEAD^{tree}") == tree


def init_repo(path: Path) -> Path:
    """Creates a git repo at path, on the branch BASE_BRANCH, that commits as the eval, and returns path."""
    path.mkdir(parents=True)
    git(path, "init", "-q", "-b", BASE_BRANCH)
    git(path, "config", "user.email", "eval@unsmell")
    git(path, "config", "user.name", "unsmell eval")
    # The round commits are scratch state, so they must not trigger the user's signing setup.
    git(path, "config", "commit.gpgsign", "false")
    return path


def snapshot(repo: Path) -> str:
    """Returns the git tree of the working directory, leaving the index and HEAD alone."""
    env = os.environ | {"GIT_INDEX_FILE": str(repo / ".git" / "eval-index")}
    git(repo, "add", "-A", env=env)
    return git(repo, "write-tree", env=env).strip()


class Line(NamedTuple):
    """A line of a diff and the path of its file."""

    path: str
    text: str


def changed_lines(patch: str) -> Iterator[tuple[str, Line]]:
    """Yields the sign ("+" or "-") and the Line of each line a git diff adds or removes.

    The lines of a deleted file carry its old path.
    """
    path, in_hunk = "", False  # git writes a file's ---/+++ header before its first hunk
    for line in patch.splitlines():
        if line.startswith("diff "):
            in_hunk = False
        elif line.startswith("@@"):
            in_hunk = True
        elif in_hunk and line.startswith(("+", "-")):
            yield line[0], Line(path, line[1:])
        elif line.startswith(("--- a/", "+++ b/")):
            path = line[6:]


@dataclass
class Delta:
    """The lines added and removed between two trees, each with its file."""

    added: set[Line] = field(default_factory=set[Line])
    removed: set[Line] = field(default_factory=set[Line])

    @classmethod
    def between(cls, repo: Path, old: str, new: str) -> Self:
        delta = cls()
        for sign, line in changed_lines(git(repo, "diff", "-U0", old, new)):
            text = line.text.strip()
            # ponytail: line-level heuristic; a moved line that changes nothing else counts too
            if len(text) > 3:
                (delta.added if sign == "+" else delta.removed).add(Line(line.path, text))
        return delta

    def reversals(self, earlier: Iterable["Delta"]) -> int:
        """Counts lines this delta brings back after an earlier delta removed them."""
        return len(self.added & set[Line]().union(*(d.removed for d in earlier)))

    def rework(self, earlier: Iterable["Delta"]) -> int:
        """Counts lines this delta removes after an earlier delta added them."""
        return len(self.removed & set[Line]().union(*(d.added for d in earlier)))


@dataclass(frozen=True)
class Series:
    """The commits the skill made on top of the fixture's base, and the delta each one brings."""

    commits: tuple[str, ...]
    deltas: tuple[Delta, ...]

    @classmethod
    def read(cls, repo: Path, start: str) -> Self:
        """Reads the commits on HEAD past BASE_BRANCH, diffing the first one against start."""
        commits = tuple(git(repo, "rev-list", "--reverse", f"{BASE_BRANCH}..HEAD").split())
        return cls(commits, tuple(Delta.between(repo, old, new) for old, new in itertools.pairwise([start, *commits])))

    @property
    def reversals(self) -> int:
        return sum(d.reversals(self.deltas[:i]) for i, d in enumerate(self.deltas))

    @property
    def rework(self) -> int:
        return sum(d.rework(self.deltas[:i]) for i, d in enumerate(self.deltas))


def copy_tree(source: Path, rev: str, repo: Path) -> None:
    """Writes the files of source at rev into repo, without any of source's history."""
    archive = subprocess.run(["git", "-C", str(source), "archive", rev], check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(repo)], input=archive, check=True)


def commit_base(repo: Path) -> None:
    """Commits the working tree as the base, then empties it for the head."""
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", "base")
    for item in repo.iterdir():
        if item.name != ".git":
            shutil.rmtree(item) if item.is_dir() and not item.is_symlink() else item.unlink()


class Commit(BaseModel, frozen=True):
    """A fixture origin that is a commit in another repo. The commit is the head, and its parent is the base."""

    source: Annotated[Path, AfterValidator(Path.expanduser)]
    rev: str = Field(alias="commit")


class Trees(BaseModel, frozen=True):
    """A fixture origin that the fixture directory holds in head/ and, unless the base is empty, in base/."""

    base: DirectoryPath | None
    head: DirectoryPath


def origin_kind(spec: object) -> str:
    """Returns "commit" when the fixture.toml data names a commit, and "trees" otherwise."""
    return "commit" if isinstance(spec, dict) and "commit" in spec else "trees"


class Fixture(BaseModel, frozen=True):
    """A changeset that the eval reviews, read from a fixture directory."""

    name: str
    check: str
    origin: Annotated[Annotated[Commit, Tag("commit")] | Annotated[Trees, Tag("trees")], Discriminator(origin_kind)]

    @classmethod
    def load(cls, path: Path) -> Self:
        """Reads the fixture stored in the directory at path.

        Errors when fixture.toml has no check, names a commit without a source, or names no commit while there
        is no head/.
        """
        spec = tomllib.loads((path / "fixture.toml").read_text())
        trees = {"head": path / "head", "base": base if (base := path / "base").is_dir() else None}
        try:
            return cls.model_validate({**spec, "name": path.name, "origin": spec | trees})
        except ValidationError as e:
            raise ValueError(f"{path}: fixture.toml is invalid: {e}") from None

    def run_check(self, repo: Path) -> subprocess.CompletedProcess[str]:
        """Runs the fixture's check in repo and returns the finished process, with its output as text."""
        return subprocess.run(self.check, shell=True, cwd=repo, capture_output=True, text=True, errors="replace")

    def materialize(self, repo: Path) -> None:
        """Creates a git repo at repo whose HEAD is the fixture's base and whose working tree is its head."""
        init_repo(repo)
        match self.origin:
            case Commit(source=source, rev=rev):
                copy_tree(source, f"{rev}^", repo)
                commit_base(repo)
                copy_tree(source, rev, repo)
            case Trees(base=base, head=head):
                if base:
                    shutil.copytree(base, repo, dirs_exist_ok=True)
                commit_base(repo)
                shutil.copytree(head, repo, dirs_exist_ok=True)


@dataclass(frozen=True)
class RunDir:
    """The directory of one eval run, which run.py fills and `changes.py extract` reads."""

    path: Path

    @classmethod
    def for_fixture(cls, fixture_name: str) -> Self:
        """Returns the directory for a new run of the named fixture."""
        return cls(CACHE / "runs" / f"{fixture_name}-{datetime.now():%Y%m%d-%H%M%S}")

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def repo(self) -> Path:
        return self.path / "repo"

    @property
    def report(self) -> Path:
        return self.path / "report.json"

    def round(self, n: int) -> "RunRound":
        """Returns round n of the run, counting the fixture's head as round 0."""
        return RunRound(self, n)

    def stamp_skill_hash(self) -> None:
        """Records which skill text the rounds ran, so that their changes can be traced to it."""
        (self.path / "skill.sha256").write_text(hashlib.sha256(SKILL_MD.read_bytes()).hexdigest())

    def skill_hash(self) -> str:
        """Returns the hash of the skill text the rounds ran, or "unknown" for a run that did not record it."""
        stamp = self.path / "skill.sha256"
        return stamp.read_text().strip() if stamp.exists() else "unknown"


class Decided(BaseModel):
    """A finding or a decisions.yaml entry of a skill run (SKILL.md §3.0), read only for its decision."""

    id: str
    decision: Decision | None = None


class FindingsFile(BaseModel):
    findings: list[Decided] = Field(default_factory=list[Decided])


Decisions = TypeAdapter(list[Decided])


class Rechecks(BaseModel, frozen=True):
    """The re-checks of one skill run (SKILL.md §3.0, step 7)."""

    made: int
    would_change: int  # the number of findings of the last re-check that would still change the code

    @property
    def settled(self) -> bool:
        """True if a re-check was made and the last one found nothing it would change. False otherwise."""
        return self.made > 0 and self.would_change == 0


@dataclass(frozen=True)
class SkillRun:
    """The directory of one skill run (SKILL.md §3.0)."""

    RECHECK: ClassVar[re.Pattern[str]] = re.compile(r"recheck-(\d+)")  # the stem of a re-check's findings file

    path: Path

    @property
    def decisions_file(self) -> Path:
        return self.path / "decisions.yaml"

    def findings_files(self) -> list[Path]:
        """Returns the skill run's findings files, ordered by name."""
        return sorted((self.path / "findings").glob("*.yaml"))

    def recheck_files(self) -> list[Path]:
        """Returns the findings files of the skill run's re-checks, in the order it made them."""
        numbered = {int(m[1]): p for p in self.findings_files() if (m := self.RECHECK.fullmatch(p.stem))}
        return [numbered[n] for n in sorted(numbered)]

    def fix_patch(self, change: str) -> Path:
        """Returns the path of the patch that the skill run wrote for the change with the given id."""
        return self.path / "fixes" / f"{change}.patch"

    def decisions(self) -> dict[str, Decision]:
        """Returns the final decision of each finding that decisions.yaml decides.

        Errors with ValidationError when decisions.yaml is not a list of entries.
        """
        entries = Decisions.validate_python(yaml.safe_load(self.decisions_file.read_text()) or [])
        return {e.id: e.decision for e in entries if e.decision}

    def rechecks(self) -> Rechecks:
        """Counts the skill run's re-checks, and the findings of the last one that would still change the code.

        A finding counts by its decisions.yaml entry. A finding with no entry counts by the re-check's own proposal.
        After RECHECK_CAP re-checks, a PLAN entry counts by the proposal too.

        Errors with ValidationError when a re-check file or decisions.yaml does not hold findings or entries.
        """
        files = self.recheck_files()
        if not files:
            return Rechecks(made=0, would_change=0)
        decided = self.decisions()
        capped = len(files) >= RECHECK_CAP
        last = FindingsFile.model_validate(yaml.safe_load(files[-1].read_text()) or {}).findings

        def would_change(finding: Decided) -> bool:
            proposed = finding.decision
            final = decided.get(finding.id, proposed)
            if capped and final is Decision.PLAN:
                final = proposed
            return final is not None and final.edits_code

        return Rechecks(made=len(files), would_change=sum(map(would_change, last)))


@dataclass(frozen=True)
class RunRound:
    """One round of an eval run: what run.py keeps of it in the run directory, and its tree in the run's repo."""

    run: RunDir
    n: int

    @property
    def log(self) -> Path:
        """The path of the round's claude output, one JSON event per line."""
        return self.run.path / f"round-{self.n}.json"

    def reply(self) -> "Reply":
        """Returns the round's claude reply.

        Errors with ValueError when its output holds no result event.
        """
        return Reply.read(self.log.read_text())

    @property
    def record(self) -> Path:
        """The path that holds the round's skill run directories (§3.0 of SKILL.md)."""
        return self.run.path / f"round-{self.n}"

    def skill_runs(self) -> list[SkillRun]:
        """Returns the round's skill runs that got as far as decisions.yaml, oldest first."""
        return [s for p in sorted(self.record.glob("*")) if (s := SkillRun(p)).decisions_file.exists()]

    def keep_record(self) -> None:
        """Moves the skill's record of the round, if it left one, out of the repo to record."""
        record = self.run.repo / ".git" / "unsmell"
        if record.exists():
            shutil.move(record, self.record)
            git(self.run.repo, "worktree", "prune")  # editors' worktrees the skill left behind

    @property
    def ref(self) -> str:
        """The ref in the run's repo that holds the round's result."""
        return f"refs/rounds/{self.n}"

    @property
    def branch(self) -> str:
        """The branch in the run's repo that holds the round's result."""
        return f"round-{self.n}"

    def tag(self, tree: str) -> None:
        """Keeps tree as the round's result, at ref and at branch in the repo.

        The result is HEAD itself when HEAD's tree is tree, and otherwise a new commit of tree on top of HEAD.
        """
        repo = self.run.repo
        commit = rev_parse(repo, "HEAD")
        if not head_holds(repo, tree):
            subject = "round 0: the changeset under review" if self.n == 0 else f"round {self.n}: left uncommitted"
            commit = git(repo, "commit-tree", tree, "-p", commit, "-m", subject).strip()
        git(repo, "update-ref", self.ref, commit)
        git(repo, "branch", "-f", self.branch, commit)

    def rechecks(self) -> Rechecks:
        """Returns the re-checks of the round's latest skill run, as SkillRun.rechecks counts them.

        A round with no skill run made none.
        """
        return runs[-1].rechecks() if (runs := self.skill_runs()) else Rechecks(made=0, would_change=0)

    def patch(self) -> str:
        """Returns the binary diff of what the round changed."""
        return git(self.run.repo, "diff", "--binary", self.run.round(self.n - 1).ref, self.ref)


class SkillRunOutcome(BaseModel):
    """What the skill run of a round left: the commits of its series, and its re-checks."""

    commits: int
    # True if the series holds the whole result. False otherwise.
    committed: bool
    rechecks: Rechecks

    def __str__(self) -> str:
        return (
            f"commits={self.commits}{'' if self.committed else ' (left uncommitted)'} "
            f"rechecks={self.rechecks.made} would_change={self.rechecks.would_change}"
        )


class Round(BaseModel):
    """One round's row in report.json.

    Rows from early runs lack the fields after round, which load as zero, or as None for skill_run.
    """

    round: int
    cost_usd: float = 0.0
    added: int = 0
    removed: int = 0
    reversals: int = 0
    rework: int = 0
    check: bool = False
    tree: str = ""
    skill_run: SkillRunOutcome | None = None

    @property
    def settled(self) -> bool:
        """True if the round's skill run settled by its re-checks, or, for a round with no skill run record, if the
        round changed nothing. False otherwise.

        A skill run that changed nothing has not settled: it may have left its fixes as patches. Every fixture plants
        smells, so a skill run with nothing to fix has failed too.
        """
        if self.skill_run is not None:
            return self.skill_run.rechecks.settled
        return self.added == self.removed == 0

    def __str__(self) -> str:
        return (
            f"round {self.round}: +{self.added} -{self.removed}{f' {self.skill_run}' if self.skill_run else ''} "
            f"reversals={self.reversals} rework={self.rework} check={'ok' if self.check else 'FAIL'} "
            f"${self.cost_usd:.2f}"
        )


class Report(BaseModel):
    """The outcome of one eval run, kept as report.json in its run directory.

    Reports from older runs also hold `workdir`, which is ignored.
    """

    run: RunDir = Field(exclude=True)  # where the report lives; not stored in it
    fixture_name: str = Field(alias="fixture")
    rounds: list[Round] = Field(default_factory=list[Round])
    # The exception that stopped the run, or None when no round raised.
    error: str | None = None

    @computed_field
    @property
    def converged(self) -> bool:
        """Checks whether the run ended without an error, on a settled round."""
        return self.error is None and bool(self.rounds) and self.rounds[-1].settled

    @computed_field
    @property
    def oscillated(self) -> bool:
        return any(r.reversals for r in self.rounds)

    @classmethod
    def load(cls, run: RunDir) -> Self:
        """Reads the run's report.json.

        Errors with ValidationError when it does not hold a report.
        """
        return cls.model_validate(json.loads(run.report.read_text()) | {"run": run})

    def save(self) -> None:
        self.run.report.write_text(self.model_dump_json(by_alias=True, indent=2, exclude_none=True))

    def __str__(self) -> str:
        return (
            f"{self.fixture_name}: {'converged' if self.converged else 'did not converge'}, "
            f"{'oscillated' if self.oscillated else 'no reversals'}. {self.run.path}"
        )


class Reply(BaseModel, frozen=True):
    """The reply of one headless claude call: its last result event, and the results of all its turns.

    A call has a turn more for each background task that finishes after the agent's answer, and the agent's report
    may be in any of them.
    """

    result: str = ""
    structured: dict[str, object] | None = Field(None, alias="structured_output")  # the reply under --json-schema
    cost_usd: float = Field(0.0, alias="total_cost_usd")  # of the whole call, all turns
    is_error: bool = False
    turns: tuple[str, ...] = ()

    @classmethod
    def read(cls, stream: str) -> Self:
        """Reads the reply from claude's stream-json output, or from a one-line --output-format json reply.

        Errors with ValueError when the output holds no result event.
        """
        events = (json.loads(line) for line in stream.splitlines() if line.startswith("{"))
        results = [e for e in events if e.get("type") == "result"]
        if not results:
            raise ValueError("no result event")
        return cls.model_validate(results[-1] | {"turns": tuple(r.get("result", "") for r in results)})

    @property
    def text(self) -> str:
        """The results of all the turns, in order."""
        return "\n\n".join(self.turns)


def outside_memory(cwd: Path | None) -> list[str]:
    """Returns the flags that keep claude from loading the CLAUDE.md files of the directories above cwd.

    Claude Code reads CLAUDE.md, CLAUDE.local.md and .claude/CLAUDE.md in every directory above the one it runs in,
    whatever CLAUDE_CONFIG_DIR says. A run's repo lives under the home directory, whose .claude/CLAUDE.md holds the
    user's own rules, such as never committing, so only the excludes keep the run steered by the skill alone.
    """
    if cwd is None:
        return []
    names = ("CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md")
    excludes = [str(d / n) for d in cwd.resolve().parents for n in names]
    return ["--settings", json.dumps({"claudeMdExcludes": excludes})]


def claude(*args: str, prompt: str | None = None, cwd: Path | None = None, log: Path | None = None) -> Reply:
    """Runs headless claude under the eval config and returns its reply.

    Args:
        args: Flags and the prompt argument, after `-p --output-format stream-json`.
        prompt: Text to send on stdin. Without it, stdin is closed.
        log: File that gets stdout. Stderr goes beside it as .stderr when there is any.

    Errors when claude exits non-zero, its stdout holds no result event, or the last one has is_error.
    """
    out = subprocess.run(
        [
            "claude",
            "-p",
            "--output-format",
            "stream-json",
            "--verbose",  # stream-json requires it
            "--no-session-persistence",
            *outside_memory(cwd),
            *args,
        ],
        input=prompt,
        stdin=None if prompt else subprocess.DEVNULL,
        cwd=cwd,
        text=True,
        capture_output=True,
        env=os.environ | {"CLAUDE_CONFIG_DIR": str(CONFIG)},
    )
    if log:
        log.write_text(out.stdout)
        if out.stderr:
            log.with_suffix(".stderr").write_text(out.stderr)
    try:
        reply = Reply.read(out.stdout)
    except (ValueError, ValidationError):
        raise RuntimeError(
            f"claude exited {out.returncode} without a JSON reply: {(out.stderr.strip() or out.stdout)[:200]}"
        ) from None
    if out.returncode or reply.is_error:
        raise RuntimeError(f"claude exited {out.returncode}: {(reply.result or out.stderr.strip())[:200]}")
    return reply


def run_skill(rnd: RunRound, args: str) -> float:
    """Runs the skill on the run's repo as the given round and returns its cost in USD.

    Errors as claude does.
    """
    return claude(
        f"/unsmell:unsmell {args}".strip(),
        "--plugin-dir",
        str(SKILL_REPO),
        "--permission-mode",
        "auto",
        "--permission-prompts",
        "none",
        # No --max-budget-usd: the agent sees the cap and skips the survey agents to stay under it.
        "--allowedTools",
        *ALLOWED,
        cwd=rnd.run.repo,
        log=rnd.log,
    ).cost_usd


def evaluate(fixture: Fixture, args: str) -> Report:
    """Runs the skill once on the fixture in a new eval run directory, and returns the report, which it also saves.

    Errors when the skill run fails. The report is saved first, with the error in it.
    """
    run = RunDir.for_fixture(fixture.name)
    fixture.materialize(run.repo)
    run.stamp_skill_hash()
    head, report = snapshot(run.repo), Report(run=run, fixture=fixture.name)
    run.round(0).tag(head)
    try:
        rnd = run.round(1)
        cost = run_skill(rnd, args)
        rnd.keep_record()
        tree = snapshot(run.repo)
        series = Series.read(run.repo, head)
        total = Delta.between(run.repo, head, tree)
        report.rounds.append(
            Round(
                round=rnd.n,
                cost_usd=cost,
                added=len(total.added),
                removed=len(total.removed),
                reversals=series.reversals,
                rework=series.rework,
                check=fixture.run_check(run.repo).returncode == 0,
                tree=tree,
                skill_run=SkillRunOutcome(
                    commits=len(series.commits),
                    committed=bool(series.commits) and head_holds(run.repo, tree),
                    rechecks=rnd.rechecks(),
                ),
            )
        )
        rnd.tag(tree)
        print(f"{fixture.name} {report.rounds[-1]}", flush=True)
    except Exception as e:
        report.error = f"{type(e).__name__}: {e}"
        raise
    finally:
        report.save()
    return report


def positive_int(text: str) -> int:
    if (n := int(text)) < 1:
        raise argparse.ArgumentTypeError(f"{text} is below 1")
    return n


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("fixtures", nargs="+", type=Path)
    parser.add_argument("--args", default="", help="the arguments the run passes to the skill, none by default")
    parser.add_argument("--jobs", type=positive_int, default=4, help="fixtures run at once")
    args = parser.parse_args()
    if not (CONFIG / ".credentials.json").exists():
        sys.exit(f"{CONFIG} has no .credentials.json. Link it to your Claude login first, see evals/README.md.")
    fixtures = [Fixture.load(f.resolve()) for f in args.fixtures]
    with ThreadPoolExecutor(args.jobs) as pool:
        runs = [(f, pool.submit(evaluate, f, args.args)) for f in fixtures]
    for fixture, run in runs:
        print(f"{fixture.name}: failed: {e}" if (e := run.exception()) else run.result())
    sys.exit(any(run.exception() for _, run in runs))


if __name__ == "__main__":
    main()
