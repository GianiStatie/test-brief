# Principles

Every pack rule names one of these (`T-NN`) and adds only what its platform
needs. The ids are stable: projects cite them.

- **T-01 Oracle.** Every parity test derives its expected value from the head
  of the last tagged branch or the configured baseline tag. Local iterations
  are never the oracle.
- **T-02 Behaviour over structure.** A test checks observable behaviour or an
  invariant. It should not fail because code was renamed, moved or refactored.
  Tests that mirror the implementation or helpers that copy production logic
  are change detectors: rewrite or delete them.
- **T-03 Risk-based coverage.** Test what you do not want to break: shipped
  contracts, data migrations, save/security invariants, input and state
  flows, and explicitly approved new behavior. Do not test every line, dead
  prototype or unshipped look.
- **T-04 Smallest useful kind.** Prefer a small deterministic unit test for
  pure logic, a scene/integration test for wiring and flow, a tagged-baseline
  artifact for parity, a full-frame capture for look, and one smoke test for
  boot. If a larger test is needed, it must earn its cost.
- **T-05 One behaviour, clear failure.** One test states one behaviour in its
  name. Failure messages say which case, input or value failed. No boolean
  wrapper (`run() -> bool`) around a single generic assertion; no loops that
  report only "expected true".
- **T-06 Isolated and deterministic.** A test restores state in teardown and
  depends on no other test's order or leftovers. No real user profile, no
  real-time sleep, no wall-clock budget in the default suite. Use a sandbox,
  fake clock, deterministic seed or frame stepping.
- **T-07 Explicit intent.** A feature test cites the decision or specification
  it checks. A parity test names its baseline tag and capture. A regression
  test names the defect it prevents.
- **T-08 No silent skips or dead tests.** A skip needs a reason and a tracked
  item or an opt-in target. Tests that keep an unwired prototype or obsolete
  artifact alive leave the default suite with the code they protect.
- **T-09 Approval is deliberate.** Baselines are captured from the tagged
  baseline, compared as received artifacts, and approved only by an explicit
  step with a reason. Coverage and mutation scores are guides, not targets;
  never weaken a check to make it pass.
- **T-10 Borrow tools, do not reinvent them.** Use the ecosystem's runner,
  scene tools, coverage, mutation and linters; this kernel owns policy,
  baseline lifecycle and portable audits, not another test engine.
