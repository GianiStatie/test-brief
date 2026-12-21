# The oracle rule

> The oracle is the head of the last tagged branch, or the baseline tag named
> in the project config. It is never current HEAD, current docs or current
> mockups. A parity test compares the candidate against artifacts recorded
> from that tagged head. Expected values typed from local iterations are
> change-detector tests and provide negative value.

## Why

A test is only as good as its oracle. If the expected value was copied from
whatever the current branch happens to do, the test locks in a local
iteration, not a shipped contract. When that iteration changes, the test
fails without finding a bug; when a real regression slips into the same
area, it may not notice because the expectation moved with it.

The reference is the last thing that actually shipped (the head of the last
tagged branch, or an explicitly named tag). If the project has no tag yet,
name a commit and record that choice as a project decision.

## What a baseline is

- A **baseline** is a set of committed artifacts captured from a tagged
  commit: fixture files, JSON output, deterministic behaviour traces, or full
  frames/screenshots.
- Every baseline has a **manifest** with the tag, commit SHA, engine/tool
  version, capture command and a hash of every artifact.
- The current tree is captured the same way into a **received** directory and
  compared with the approved baseline. A mismatch is a finding; it is never
  silently replaced.
- Baselines change only through an explicit approval step with a reason and,
  when the change is intentional, a decision reference. The approval records
  who changed the baseline and why.

## Two labels for tests

- **parity**: the behavior existed in the tagged baseline and must still
  match it. Its oracle is a baseline artifact or an invariant derived from
  the baseline.
- **feature**: the behavior is new or intentionally changed after the tag.
  Its oracle is an owner decision or specification, not the baseline. It
  cites that decision and tests the agreed behavior and invariants, not
  incidental geometry or copy that is still being iterated.

A test that is neither parity nor tied to an approved decision is a
candidate to delete or rewrite.

## Intentional changes: the deviation ledger

When a post-tag decision intentionally changes a shipped area, record it in
`.test-brief/deviations.json`:

```json
{
  "version": 1,
  "deviations": [
    {
      "area": "movement physics",
      "decision": "D-190",
      "reason": "owner-approved feel change; new movement contract replaces the tagged one",
      "paths": ["src/player"]
    }
  ]
}
```

The parity gate excludes or allowlists only areas with a matching deviation
entry. Everything else still answers to the tagged baseline.

## Look and feel

Behavior, focus, input and state rules are good automated tests while a
screen is being built. Exact look pins (layout rectangles, fonts, colours,
pixel positions, copy) are only baselines for a screen that is signed off as
done or shipped. Before that, use invariants (inside its parent, no overlap,
focus order, readability) and full-frame captures for owner review. This
keeps local iteration from generating hundreds of tests that break on the
next look pass.

## Rolling forward

When the project cuts a new tag, that tag becomes the new oracle. Capture
the new baseline from it, review the diff against the previous baseline, and
reset or review the deviation ledger. The process re-baselines on release,
not on every local commit.

## When a baseline change is a bug

If the candidate differs from the approved baseline:

1. Treat it as a regression unless a decision intentionally changed that
   behavior.
2. Fix the code, or add/point to the decision and update the deviation
   ledger.
3. Only then run the explicit approval step. Never update the expected values
   in the same commit as the behavior change without recording the reason.

## References

- Change-detector tests considered harmful (Google Testing Blog, 2015):
  <https://googblogs.com/testing-on-the-toilet-change-detector-tests-considered-harmful>
- Kent Beck, Test Desiderata: <https://testdesiderata.com/>
- Software Engineering at Google, chapter 11 (test sizes, the Beyonce rule,
  coverage cautions): <https://abseil.io/resources/swe-book/html/ch11.html>
- ApprovalTests (approved/received workflow):
  <https://github.com/approvals/ApprovalTests.Python>
- The Open Catalog of Test Smells: <https://testsmells.org/pages/testsmells.html>
