# Godot pack

Platform rules for GDScript and Godot 4 projects. Each rule names the method
principle it serves; add project specifics in the project's own skill/policy.

## Runner and layout (T-04, T-06)

- Use **gdUnit4** (GDScript framework vendored or installed as an addon).
  Suites live under `godot/tests/<domain>/test_<topic>.gd` (or the project's
  `test_dirs`), extend `GdUnitTestSuite` and name tests `test_<behaviour>`.
  Discovery is automatic; no per-test scene or hand-edited runner.
- Keep a fresh isolated copy of the project and a custom `user://` directory
  for tests, with deterministic secrets fixtures, so tests never touch the
  developer's real saves or settings. Reports stay in the temp copy.
- Check the engine version is the pinned one before running. Run the focused
  suite while iterating and the full suite before finishing.
- The upstream CLI supports repeated `-a` targets and `-i suite:test`
  exclusions; expose multi-target/selection in the project wrapper rather
  than copying the project per invocation.

## gdUnit4 features to use (T-03, T-05, T-06)

- **Scene Runner**: `var runner := scene_runner("res://...")` manages a
  scene, simulates actions, keys, mouse and touch input, awaits frames
  (`await runner.simulate_frames(n, delta_ms)`) and can scale time
  (`runner.set_time_factor(5)`). Use it for input and flow tests instead of
  calling private `_on_...` handlers or sleeping with `create_timer`.
- **Fuzzers**: tests can take a `fuzzer := Fuzzers.rangei(...)` (or custom
  `Fuzzer` extending `Resource`) plus `_fuzzer_iterations` and
  `_fuzzer_seed`. Use for level-code parsing, save payloads and numeric
  ranges; keep CI iterations modest with a fixed seed.
- **Parameterized tests**: `_test_parameters := [[...], ...]` turns each row
  into a reported case. Use instead of loops that hide which row failed.
- **Hooks**: `before`/`after` once per suite (read-only resources);
  `before_test`/`after_test` per case for mutable state and cleanup. Always
  use `auto_free()` for nodes that should not become orphans. `Session Hooks`
  (`GdUnitTestSessionHook`) can run global setup/teardown or reporting once
  per run.
- **Assertions and settings**: use real assertion methods and
  `override_failure_message(...)` inside loops. GdUnit4 can treat
  `push_error()` and script errors as failures, has a per-test `timeout`
  parameter, and has optional flaky-retry settings. Use retries only to
  detect/report flaky tests, never to hide them.
- Reports: gdUnit4 writes JUnit XML and HTML; publish them in CI.

## Baseline capture for Godot (T-01, T-09)

- Capture artifacts from a clean `git worktree` of the baseline tag. The
  capture command receives `TEST_BRIEF_WORKTREE`, `TEST_BRIEF_OUT`,
  `TEST_BRIEF_TAG` and `TEST_BRIEF_SHA`; use a project script that runs the
  tag's own layout/engine, or records the engine version in the manifest.
- Useful baselines:
  - save fixtures generated from historical data scripts/commits (already
    the model for save migration tests);
  - level parse/encode round-trip output for every campaign level;
  - deterministic fixed-input gameplay traces (position, state, observations)
    recorded from the baseline tag, not just current-vs-current;
  - approved full-frame screenshots for shipped/done screens, with
    provenance and review.
- Tag worktrees may predate a repo layout move or engine upgrade. Either run
  the tag's project at its own layout/engine or record that move as an
  approved deviation; never compare silently across an unrecorded engine
  change.
- Do not pin exact UI rectangles, fonts, colours or copy from an in-progress
  branch in unit tests. Use layout/focus/state invariants while a screen is
  in work, and approve full-frame baselines only for done/shipped screens
  (T-01, T-02, T-07).

## Toolbox (T-10)

| Tool | Use | Note |
|---|---|---|
| gdUnit4 | runner, assertions, Scene Runner, fuzzers, parameterized tests, mocks/spies, hooks | preferred runner |
| gdUnit4-coverage | line/function/branch coverage, LCOV, filters | needs gdcov patched runner and gdUnit4 >= 6.2.3; opt-in gap finder |
| nano-coverage-godot | GDExtension coverage via gdUnit4 session hook, headless, LCOV | alpha; alternative when a patched engine is unwanted |
| gdmutant | mutation testing for GDScript on gdUnit4/GUT/command runner; `--since`, `--jobs`, HTML, GitHub Action | 0.x; scope to changed/core files; exits 0 with survivors |
| gdlint / gdformat (gdtoolkit), gdstyle | lint/format/static checks | run before tests in CI |
| gdUnit4-action | GitHub Action: Godot setup/cache, gdUnit4 run, JUnit report publishing, warnings-as-errors | borrow report publishing/caching if keeping a custom wrapper |
| GUT | alternative framework (doubles, spies, parameterized, inner test classes, JUnit) | no need to switch from gdUnit4 |

## GDScript audit rules (T-05, T-06, T-08)

`test-brief audit` detects:
- `func run() -> bool` legacy wrappers (`legacy-run-wrapper`) and
  `assert_bool(run()).is_true()` (`boolean-wrapper-assertion`);
- `do_skip := true` permanent skips (`permanent-skip`);
- `create_timer(` / `OS.delay(` waits (`time-wait`);
- test functions with no assertion (`missing-assertion`);
- duplicate test function names (`duplicate-test-name`).

Also watch for: tests reaching into private fields/handlers more than the
flow needs, mirror helpers that copy production logic, tests only kept alive
by deleted/unwired prototypes, and fixture paths that no longer exist (use
the real `SaveManager.SAVE_PATH` and cleanup in teardown).

## Project additions

The project's own skill (for example a game-specific UI or save skill) adds
its rules on top of this pack. Project docs and decisions win a conflict with
the pack.
