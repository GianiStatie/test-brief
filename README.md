# test-brief

A test policy, baseline workflow, platform packs and small CLI for projects
worked on with an agent. It carries the know-how between repos without
copying any project's tests, fixtures or decisions.

The CLI runs no model of its own, never commits, and uses the Python standard
library only, Python 3.9+.

```bash
test-brief init --packs godot
test-brief audit
test-brief baseline resolve
test-brief baseline capture saves
test-brief baseline compare saves
test-brief baseline approve saves --reason "intentional change" --decision D-12
test-brief check
```

## The core rule: the oracle rule

> The oracle is the head of the last tagged branch, or the baseline tag named
> in the project config. It is never current HEAD, current docs or current
> mockups. A parity test compares the candidate against artifacts recorded
> from that tagged head. Expected values typed from local iterations are
> change-detector tests and provide negative value.

The full text is in `testbrief/method/oracle.md`.

## Three layers

| Layer | Holds | Lives in | Owned by |
|---|---|---|---|
| **Method** | Oracle rule, principles `T-NN`, process, smells, validation toolkit, templates | `testbrief/method/` | Kernel |
| **Packs** | Platform rules for `godot`, `python`; each names the principle it serves | `testbrief/packs/` | Kernel |
| **Project** | Policy, config, deviation ledger, allowlist, baseline artifacts, tests | `.test-brief/` plus the project's own docs | Project |

A project chooses packs: a Godot project takes `godot`, a Python project
`python`, a mixed repo both.

## In a project

`test-brief init` writes, and `test-brief upgrade` refreshes, the files the
kernel owns:

| Path | What |
|---|---|
| `.test-brief/method/*.md` | the method, as text an agent reads |
| `.test-brief/packs/<pack>.md` | the packs the project chose |
| `.claude/skills/test-brief/SKILL.md` | the agent skill |
| `.test-brief/manifest.json` | hashes of the kernel files as written |

`init` also writes the project-owned starting files, once and never again:

| Path | What |
|---|---|
| `.test-brief/config.json` | packs, test directories, baseline tag/captures, audit allowlist |
| `.test-brief/policy.md` | the project's own test policy |
| `.test-brief/deviations.json` | ledger of intentional post-tag changes |

A kernel file edited in a project is left alone and reported, so an edit is
either a rule for the project's own policy or a lesson for the kernel.

## Commands

| Command | What it does |
|---|---|
| `init [--packs a,b] [--test-dir D ...]` | set a project up, or add packs/test dirs |
| `upgrade [--check] [--force]` | refresh kernel files; `--check` only says what would change |
| `audit [--json]` | scan test dirs for portable test smells; exit 1 on findings |
| `baseline resolve [--json]` | show the resolved baseline tag and commit |
| `baseline capture <name>` | capture approved artifacts from a clean worktree at the baseline tag |
| `baseline compare <name>` | capture the current tree as received and compare to approved; exit 1 on drift |
| `baseline approve <name> --reason R [--decision D]` | promote received to approved with provenance |
| `check [--kernel]` | is the project setup and baseline bookkeeping still true? |

### Baseline capture

Configure named capture commands in `.test-brief/config.json`:

```json
"baseline": {
  "strategy": "tag",
  "tag": "v1.2.0",
  "engine": "4.7.2",
  "captures": {
    "saves": {
      "command": "python3 tools/capture_baseline.py saves",
      "workdir": ".",
      "timeout": 300
    }
  }
}
```

The capture command receives:

- `TEST_BRIEF_OUT` - where to write artifacts (created for you)
- `TEST_BRIEF_WORKTREE` - the project root at the baseline tag, or the current tree for `compare`
- `TEST_BRIEF_ROOT` - the consumer project root (useful to invoke a capture script not in the tag)
- `TEST_BRIEF_TAG`, `TEST_BRIEF_SHA`, `TEST_BRIEF_NAME`

`capture` runs inside a temporary `git worktree` at the baseline commit and
writes `.test-brief/baseline/approved/<name>/` with a `manifest.json` holding
tag, SHA, engine, command and file hashes. `compare` writes
`.test-brief/baseline/received/<name>/` and reports missing, extra and changed
files (with a unified diff for text artifacts). `approve` requires a reason
and records optional `--decision`.

If the baseline tag predates a repo layout or engine move, the capture
command must use the tag's own layout/engine or record the move as a
deviation. `test-brief check` verifies approved manifests and artifact hashes.

## Audit rules

`test-brief audit` checks test files under the configured `test_dirs`:

- **GDScript**: `legacy-run-wrapper`, `boolean-wrapper-assertion`,
  `permanent-skip`, `time-wait`, `missing-assertion`, `duplicate-test-name`.
- **Python**: `time-wait`, `permanent-skip`, `missing-assertion`,
  `duplicate-test-name`, `conditional-assertion`, `broad-exception`, plus
  syntax errors.

Allow an existing finding narrowly in `.test-brief/config.json`:

```json
"audit": {
  "allow": [
    {"path": "tests/old_suite.gd", "rule": "permanent-skip", "reason": "tracked in A43 until retrain"}
  ]
}
```

An allow entry that matches nothing is reported, so the allowlist only
shrinks.

## Pack guidance

- **Godot** (`test-brief/packs/godot.md`): gdUnit4 runner, Scene Runner for
  input and frame simulation, fuzzers, parameterized tests, timeouts,
  session hooks, JUnit reports; gdmutant for mutation checks;
  gdUnit4-coverage / nano-coverage-godot as gap finders; gdtoolkit/gdstyle
  for lint/format; tagged worktree captures for fixtures, traces and
  approved full frames.
- **Python** (`test-brief/packs/python.md`): pytest, fixtures/sandbox,
  ruff `PT` rules, Hypothesis, ApprovalTests / pytest-regressions / syrupy,
  mutmut/cosmic-ray, coverage.py.

## Install in another repo

Vendor it as a git submodule and call the wrapper:

```bash
git submodule add https://github.com/GianiStatie/test-brief.git tools/vendor/test-brief
tools/vendor/test-brief/bin/test-brief init --packs godot
```

`upgrade` refreshes the copied method/pack/skill from the submodule. The
submodule itself can be installed with `pip install -e .` if you prefer the
`test-brief` command on your PATH; `bin/test-brief` works without install.

## Tests

```bash
python3 -m unittest discover -s tests -t .
```
