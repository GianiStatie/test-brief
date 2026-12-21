---
name: test-brief
description: Use when adding, changing, deleting, auditing or planning tests, choosing what deserves a test, handling a baseline/golden comparison, a flaky test or a skip. Reads the project's test policy, oracle baseline and language pack and applies the method instead of snapshotting local iterations.
---

# test-brief

The owner decides what matters and what ships. Your tests protect that, and
the oracle is the tagged baseline or an explicit decision, never whatever the
current branch happens to do.

## Never skipped

1. Read `.test-brief/config.json`, `.test-brief/policy.md` and
   `.test-brief/deviations.json` before changing tests. Read the method in
   `.test-brief/method/` and the chosen packs in `.test-brief/packs/`; load
   the project's own test skill too if it has one.
2. State the oracle before writing a test: a tagged baseline artifact
   (`parity`), an owner decision or spec (`feature`), or a repeated defect
   (`regression`). If the only answer is "the branch does this now", stop.
3. For every `parity` test use the last tagged branch head or the configured
   tag (`test-brief baseline resolve`), never current HEAD, current docs or
   current mockups. Record provenance.
4. Do not pin exact look, copy, geometry or palette of an in-progress screen.
   Use behavior/flow/invariant tests while it is in work; pin approved
   full-frame baselines only when it is done or shipped.
5. No silent skips, no auto-updated snapshots, no loosened checks. A baseline
   update needs an explicit approval step with a reason and, if intentional,
   a decision. A skip needs a reason and tracked exit condition.
6. A test that mirrors production logic, keeps dead/unwired code alive, or
   exists only to preserve a local iteration is a change detector: rewrite or
   delete it.
7. Run `test-brief audit` on changed tests and fix or allowlist findings with
   a reason; allowlists only shrink. Then run the project's focused tests,
   and the full suite before finishing.

## Sources

- **Primary:** `.test-brief/policy.md`, `.test-brief/method/oracle.md`,
  `.test-brief/method/principles.md`, then the relevant pack in
  `.test-brief/packs/`.
- **Fallback:** `test-brief check` for setup/baseline health and
  `test-brief audit` for portable smells.
- **Last resort:** general knowledge, with anything unsure flagged.

Files under `.test-brief/method/`, `.test-brief/packs/` and this skill belong
to the kernel: never edit them here. Put project rules in
`.test-brief/policy.md`, `.test-brief/deviations.json` or the project's own
docs and skill.

## The loop

1. **Orient.** Read the policy, baseline tag, deviations and the module the
   change touches (or its system doc). Confirm whether the behavior is
   shipped parity, an approved new feature or a regression.
2. **Choose the kind.** Unit for pure logic/data; scene/integration for
   input/state/wiring; baseline capture/approval for shipped outputs; smoke
   for boot; static checks for style. Keep it as small and deterministic as
   it can be.
3. **Write or rewrite.** One behavior per test, descriptive name, setup and
   cleanup in hooks/sandbox, real assertions with context in loops, public
   paths for flow risks. For a regression, see it fail on the old code.
4. **Baseline.** Capture from the tag worktree for parity. Compare candidate
   into `received/`; on intentional change record the decision/deviation and
   approve with a reason. Never edit expected values casually.
5. **Check.** Run the audit and focused tests. If a test is redundant,
   brittle, dead or a change detector, delete/merge it and say which.
6. **Report.** Say what was tested, what oracle it uses, what was deleted or
   skipped and why, and what you could not verify. Do not report a test you
   did not run as passed.
