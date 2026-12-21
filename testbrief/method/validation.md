# Validation toolkit

Each method below answers a different question. Pick the smallest one that
can answer it.

## The oracle (parity baseline)

**Question:** does the candidate still match shipped behaviour?
**Method:** capture artifacts from the baseline tag worktree, capture the
candidate, compare. Use `test-brief baseline capture/compare`.
**Artifacts:** save fixtures, serialized outputs, level/analysis data,
deterministic traces, approved full-frame screenshots.
**Caveat:** record the engine/tool version and keep the comparison inside
one version or record the upgrade as a deviation.

## Differential testing

**Question:** does the new implementation behave like the reference?
**Method:** run the same inputs through the tagged baseline implementation
and the candidate, compare observable outputs. In game engines where two
builds are awkward in one process, record baseline traces/fixtures from the
tag and compare the candidate against them.
**Watch:** comparing the current build against itself only tests
determinism, not parity. Name the test for what it actually proves.

## Approval / golden-master testing

**Question:** is this output intentionally different?
**Method:** commit approved files; on mismatch write received files and show
a diff; a person approves the change with a reason. ApprovalTests and
snapshot libraries use this approved/received pattern.
**Rules:** never auto-pass a missing snapshot; never bulk-update; keep
snapshots small and semantic; review every diff. Good for approved baseline
artifacts and done-screen captures, not for in-progress local iteration.

## Mutation testing

**Question:** would the tests notice if this line changed?
**Method:** mutate operators/booleans/constants/deleted statements and rerun
tests; a surviving mutant is a gap. GDScript has `gdmutant` (0.x, works with
gdUnit4/GUT/command runner, supports `--since`, `--jobs`, HTML and GitHub
Actions). Other stacks have Stryker, PIT, mutmut, cargo-mutants.
**Rules:** scope to changed or core files, start small, triage survivors as
missing assertion / missing case / dead code / equivalent mutant. A mutation
score is a direction, not a target.

## Coverage

**Question:** which code did the tests execute?
**Method:** line/branch/function coverage (for Godot: gdUnit4-coverage with
the gdcov runner, or nano-coverage-godot; for Python: coverage.py).
**Rules:** use as a gap finder, exclude tests/addons, and remember a covered
line is not a checked behavior. Do not set a percentage as the only gate or
turn a floor into a ceiling.

## Fuzzing and property-based testing

**Question:** what about inputs I did not think of?
**Method:** generate inputs from a seeded generator, assert a property
(invariant, round-trip, monotonicity, bounds), shrink failures. GDScript has
gdUnit4 fuzzers (`Fuzzers.*`, custom `Fuzzer`); Python has Hypothesis; other
stacks have fast-check, proptest, jqwik.
**Rules:** fix seeds in CI, use a modest iteration count in the default
suite and a larger run locally/nightly. Good for parsers, save payloads and
serialization.

## Smoke and static checks

**Question:** does it boot / parse / follow the agreed conventions?
**Method:** one smoke test for boot and a level load; format/lint/parse
checks; test-smell audit. Keep smoke shallow; it catches wiring breakage,
not behavior. Run static checks before the test suite.

## Screenshots and human review

**Question:** does it look and feel right?
**Method:** full frames of the running game at the real window size, same
state before/after, reviewed by the owner. Pin approved look baselines only
for done/shipped screens. Automated geometry/layout invariants help avoid
overlap and overflow; they do not judge taste.
