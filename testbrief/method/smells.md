# Test smells and review rules

A catalog adapted from the Open Catalog of Test Smells and tsDetect
(<https://testsmells.org/pages/testsmells.html>), with the checks this
project can make portable.

| Smell | What it looks like | Detection / fix |
|---|---|---|
| Assertion Roulette | many assertions with no messages, one generic failure | use parameterized cases or a failure message naming the input; split unrelated assertions |
| Boolean wrapper / Unknown Test | `run() -> bool` plus one `assert_bool(run()).is_true()`, or a test with no assertion | rewrite as individual tests with real assertions; audit rule `legacy-run-wrapper`, `boolean-wrapper-assertion`, `missing-assertion` |
| Conditional Test Logic | `if`/`for`/`while` decides whether an assertion runs; early `return false` inside a helper | split branches into parameters/cases; audit rule `conditional-assertion` for assertions |
| Dependent Test | tests rely on order, shared singletons, shared theme resource, leftover save files | restore state in `after_test`; use a sandbox; run random order periodically |
| Duplicate Assert | the same assertion appears twice in one test | remove the duplicate; audit rule `duplicate-test-name` catches duplicate names, review catches duplicate assertions |
| Eager / Verbose Test | one test covers many behaviours in a long helper chain | one behavior per test; parameterize data sets |
| General Fixture | broad setup builds scenes every test does not use | move setup to the tests that need it; shared read-only only in `before` |
| Ignored Test | permanent skip (`do_skip := true`, `@skip`, `pytest.mark.skip`) | reason + tracked item + exit date, or move to opt-in target; audit rule `permanent-skip` |
| Magic Number Test | hard-coded local rectangles, font sizes, pixel values in asserts | named constants or baseline artifacts; if it is unshipped look, use invariants/captures |
| Mystery Guest | real user profile/settings file, external service, hidden global state | sandbox profile/fake; restore in teardown; keep fixtures explicit |
| Sleepy Test | `create_timer`, `time.sleep`, wall-clock frame loop | frame stepping, fake clock, scene-runner time factor; audit rule `time-wait` |
| Redundant Print | debug prints left in tests | log through assertions/diagnostics; remove |
| Redundant Assertion | always-true or duplicated assertion | delete or assert the actual behavior |
| Resource Optimism | assumes a fixture/file exists without checking | assert fixture presence with a helpful message, or create it in setup |
| Sensitive Equality | asserts a stringified/serialized representation when a semantic check exists | assert fields or use the owner's comparison helper |
| Change Detector | expected values copied from current code or current iteration | oracle rule (T-01/T-02); rewrite or delete |

## Borrowed lint rules

When adding a test-smell check or review rules for a language, steal the
names and intent from established linters:

- **ESLint Playwright**: `no-skipped-test`, `no-conditional-in-test`,
  `no-conditional-expect`, `no-wait-for-timeout`, `max-expects`,
  `max-nested-describe`, `no-identical-title`, `require-annotation-reason`.
- **Ruff pytest style**: `PT018` composite assertion, `PT016` fail without
  message, `PT015` assert always false, `PT017` assert in except,
  `PT022` useless yield fixture.
- **Go testifylint**: `bool-compare`, `expected-actual`, `float-compare`,
  `empty`, `len`, `suite-extra-assert-call`.
- **Python test-smell detectors**: `PyNose`, `zorilla` (for example
  `sleep-in-test`, `no-assertion`, conditional logic).

The audit tool implements only the portable rules that can be checked
without a language server. Keep the rest as review rules in the project's
policy or pack.
