# Test review checklist

- Oracle named: tagged baseline parity, owner decision/spec, or repeated defect.
- Test is the smallest kind that can catch the failure.
- One behavior per test; the name says the behavior.
- Failure message names the case/input/value; no boolean wrapper.
- State restored in teardown; no order dependence, real profile or sleep.
- No private internal reach-around unless the risk is isolated logic.
- In-progress look/copy/layout is not pinned; approved baselines only for
  done/shipped screens.
- Skips have a reason and exit condition; no dead/prototype tests kept alive.
- Baseline changes have a reviewed diff and an approval reason; intentional
  changes have a deviation entry and decision.
- `test-brief audit` is clean or the allowlist entry is narrow and reasoned.
- Focused tests and the full suite ran; report what was not verified.
