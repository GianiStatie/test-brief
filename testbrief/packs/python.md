# Python pack

Platform rules for Python projects. Each rule names the method principle it
serves.

## Runner and layout (T-04, T-06)

- Use `pytest` (or the project's existing unittest runner) with tests under
  `tests/`. Keep one test per behavior, named `test_<behaviour>`.
- Use fixtures for setup/teardown; keep them narrow and put cleanup in
  fixtures/finally so it runs when an assertion fails. Never share mutable
  global state across tests.
- Use `tmp_path` for files, `monkeypatch` for environment/globals, fakes for
  network/time. A real network or `time.sleep` is not a unit test.
- Run focused files while iterating and the full suite before finishing;
  keep CI pinned to the supported Python version(s).

## Static checks and test rules (T-02, T-05, T-08)

- Add `ruff` with `flake8-pytest-style` (`PT`) rules to static checks:
  - `PT018` composite assertion: split so one failure names one check;
  - `PT016` fail without message: state why;
  - `PT015` assert always false: replace with `pytest.fail` with a message;
  - `PT017` assert in except: use `pytest.raises`;
  - `PT022` useless yield fixture: use `return`.
- Borrow Playwright/ESLint test rules where analogous: no skipped tests
  without reason, no conditional assertions, no real-time waits, bounded
  assertions per test, no duplicate titles.
- `test-brief audit` detects in Python tests:
  - `time.sleep`/`asyncio.sleep` (`time-wait`);
  - skip decorators/marks (`permanent-skip`);
  - test functions with no assertion (`missing-assertion`);
  - duplicate test names in the same scope (`duplicate-test-name`);
  - `assert` inside conditional/loop/try blocks (`conditional-assertion`);
  - `except Exception`/bare `except` (`broad-exception`).

## Baselines and approvals (T-01, T-09)

- Configure a capture command that writes baseline artifacts to
  `$TEST_BRIEF_OUT` (JSON outputs, generated files, deterministic traces).
  `test-brief baseline capture` runs it in a temporary worktree at the tag.
- For Python-only projects, ApprovalTests (`approvaltests`),
  `pytest-regressions`, or `syrupy` provide approved/received workflows; keep
  the same rules: review diffs, never auto-update, never pass a missing
  snapshot in CI.
- Good properties for Hypothesis property-based tests: serialization
  round-trips, parser invariants, monotonicity, bounds. Pin the seed in CI
  and use a small example count in the default suite.
- Coverage (`coverage.py`, pytest-cov) is a gap finder, not the goal. Mutation
  testing (`mutmut` or `cosmic-ray`) scoped to changed core files is a better
  check that assertions actually catch changes.

## Toolbox (T-10)

| Tool | Use |
|---|---|
| pytest | runner |
| ruff (with `PT` rules) | lint/format and pytest-style rules |
| Hypothesis | property-based/fuzz tests |
| approvaltests, pytest-regressions, syrupy | golden/approval artifacts |
| coverage.py / pytest-cov | opt-in coverage gap finder |
| mutmut / cosmic-ray | mutation testing for changed/core files |
