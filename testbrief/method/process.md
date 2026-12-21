# Process

## Choosing what to test

Before writing a test, answer three questions:

1. **What is the oracle?** A tagged baseline artifact (`parity`), an owner
   decision or spec (`feature`), or a defect that must not return
   (`regression`). If the answer is "whatever the branch does now", do not
   write the test.
2. **What is the blast radius?** Save data and migrations, security, level
   parsing, physics/state rules and input flows are high risk. Local layout
   coordinates and copy of a screen still being iterated are low risk and
   likely to change.
3. **What is the smallest kind that catches it?**

| Kind | Use for | Characteristics |
|---|---|---|
| Unit | formulas, parsers, data transforms, config validation, rules | one process, deterministic, no engine scene needed where possible |
| Scene / integration | input routing, state machines, scene wiring, editor flows, save round-trips | real scene tree, fakes at external boundaries, restored state |
| Parity / golden | shipped output, saves, level codes, deterministic traces, approved screens | artifact plus manifest captured from the baseline tag; received vs approved compare |
| Screenshot / review | look, motion, composition, readability | full frames at the real window size, approved only when a screen is done or shipped |
| Smoke | boot, menu load, one level load | one or two cheap checks; catches catastrophic wiring breakage only |
| Static / lint | formatting, parse errors, style rules, portable test smells | cheap, runs before the test suite |

Per Google's test sizes, a **small** test runs in one process without sleeping
or doing real I/O/network. Use a sandbox or fake to keep tests small. A test's
size is about resources and determinism, not line count.

## Writing a test

1. Name the behaviour: `test_a_tampered_save_recovers_from_backup`, not
   `test_save_score`.
2. Build the smallest setup that reaches the behavior. Use the project's
   sandbox/helpers; do not copy `_remove_test_save` into every file.
3. Put setup and cleanup in `before_test`/`after_test` (and `before`/`after`
   only for read-only shared resources). Cleanup must run even when an
   assertion fails.
4. Assert observable outcomes with real assertion methods. In loops or data
   tables, either use the framework's parameterized tests or attach a failure
   message naming the input/case.
5. Do not reach into private handlers or fields when the risk is input
   routing; drive the public input path. A private probe is acceptable only
   for isolated pure logic and then says so.
6. For a regression, write the test first, see it fail on the old code, then
   fix the code.
7. Run the focused suite while iterating, then the full suite once before
   finishing.

## Test smells and audits

`test-brief audit` checks portable, high-signal smells across the configured
test directories: boolean wrappers, permanent skips, real-time waits, empty
tests without assertions, duplicate test names, conditional assertions and
broad exception catches. An allowlist entry must name the path, rule and a
reason; the audit fails on allow entries that no longer match anything so the
allowlist only shrinks.

Review tests for the broader smells in `smells.md` during code review. When
an audit finding is intentional, either fix it, move the test to an opt-in
target, or add a narrow allow entry with a reason. Never broaden an allow
pattern to hide a new case.

## Baselines and approvals

The baseline is the last tagged branch head (or `.test-brief/config.json`'s
named tag). Configure named capture commands in `config.json`:

```json
"baseline": {
  "strategy": "tag",
  "tag": "v1.2.0",
  "engine": "4.7.2",
  "captures": {
    "saves": {"command": "python3 tools/capture_baseline.py saves", "workdir": ".", "timeout": 300}
  }
}
```

The command receives `TEST_BRIEF_OUT` (where to write artifacts),
`TEST_BRIEF_WORKTREE` (the project/worktree root), `TEST_BRIEF_ROOT` (the
consumer project root), `TEST_BRIEF_TAG` and `TEST_BRIEF_SHA`.

Commands:

- `test-brief baseline resolve` shows the tag and commit.
- `test-brief baseline capture <name>` checks out the tag in a temporary git
  worktree, runs the capture command there and writes
  `.test-brief/baseline/approved/<name>/` plus `manifest.json`.
- `test-brief baseline compare <name>` runs the same capture on the current
  tree into `.test-brief/baseline/received/<name>/` and reports missing,
  extra and changed artifacts. It exits non-zero on drift.
- `test-brief baseline approve <name> --reason "..." [--decision D-12]`
  promotes received to approved. It refuses in CI and requires a reason.

When the tag predates a layout or engine move, run the capture in a way that
uses the tag's own layout/engine, or record that move in the deviation
ledger and baseline manifest. Do not silently compare across an unrecorded
engine change.

## Deviations

Intentional post-tag changes go in `.test-brief/deviations.json` with the
area, decision id and reason. The baseline compare/CI gate excludes only
paths or captures covered by a deviation. If a new decision changes behavior
that has a baseline, update the deviation entry first and then approve the
new baseline. When a new release is tagged, roll the baseline forward and
review the ledger.

## Skips, flaky tests and deletion

- A skip needs a reason and an owner or tracked item (for example a backlog
  row) plus an exit condition. Prefer moving a quarantined test to an opt-in
  target so the default suite does not count a skipped placeholder as
  healthy.
- A flaky test is a bug report. Find the shared state, sleep, real clock or
  order dependency. Do not enable automatic retries as a permanent policy;
  if a framework retry mode is used, it must report the test as flaky.
- Delete tests when the behavior, feature or experiment is deleted. A test
  that keeps dead code or an unwired prototype alive is worse than no test.
- Coverage and mutation tools are audits: use coverage to find unexercised
  risk, and mutation testing to find tests that stay green when behavior
  changes. Never chase 100% or fail CI on a coverage percentage alone.

## CI

The default CI gate should run, in order:

1. static checks (format/lint, docs or schema checks);
2. the fast deterministic unit/integration suite;
3. baseline parity comparisons for configured captures;
4. optionally a scoped mutation or audit report, not a blocking score.

Keep wall-clock benchmarks, expensive mutation runs, full-campaign AI benches
and experimental prototypes outside the default gate or behind explicit
opt-in targets. Publish the test report (JUnit/HTML) so failures are visible
in CI.

## Retiring a test

Retire a test when none of these is true:

- it protects shipped behavior against the tagged baseline (`parity`);
- it protects an approved decision or spec (`feature`);
- it protects a repeated defect (`regression`);
- it guards a high-risk invariant (security, data loss, crash, corruption).

Move it to an opt-in target if it guards a prototype or slow experiment.
Rewrite it if it is a change detector or reaches around the behavior it
claims to test.
