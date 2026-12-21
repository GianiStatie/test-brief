# Test policy

Project packs: {{packs}}
Test directories: {{test_dirs}}

## Oracle and baseline

- Baseline tag/branch head: _(name the tag or commit; set it in `.test-brief/config.json`)_
- The baseline is the head of that tagged branch; current HEAD and current
  mockups are never the oracle.
- Parity tests compare against approved artifacts captured from that tag;
  feature tests cite the owner decision/spec they check; regression tests
  name the defect they prevent.
- Look and feel: pin full-frame captures only for done/shipped screens; use
  behavior, flow and layout invariants while a screen is in work.

## Test kinds

- Unit: pure logic, parsers, data transforms, config rules.
- Scene/integration: input, state machines, scene wiring, editor/save flows.
- Parity/golden: baseline artifacts with manifest provenance.
- Smoke: boot and one level/page load.
- Static: format/lint, parse checks and `test-brief audit`.

## Deviations

Intentional changes after the baseline tag are listed in
`.test-brief/deviations.json` with an area, decision and reason. On a new
release tag, roll the baseline forward and review the ledger.

## Fixtures and isolation

- Sandbox profile/temp directory per suite; cleanup in teardown even on
  failure.
- Restore globals and settings in `after_test`; no real user data, no
  real-time sleeps in the default suite.
- Shared helpers live in a support module; do not copy cleanup code.

## Failure messages and skips

- Loops/parameter tables report the failing case; no boolean wrappers around
  one generic assertion.
- A skip needs a reason and a tracked item/exit condition; otherwise move the
  test to an opt-in target or delete it.
- A flaky test is a bug; do not hide it behind retries.

## CI gates and tools

- Commands: _(fill in the project's focused/full test command, lint/format,
  baseline compare and audit commands)_
- Publish JUnit/HTML reports.
- Coverage and mutation runs are opt-in audits, not percentage targets.

## Retire

Delete tests with the feature or experiment they protected. Rewrite change
detectors. Keep only parity, approved feature, regression and high-risk
invariant tests.
