# Templates

`test-brief init` writes two project-owned starting files and leaves them
alone afterwards:

- `.test-brief/policy.md` from `testbrief/templates/policy.md`: the
  project's own test policy. Fill in the baseline tag, risk priorities,
  deviations and CI commands. Edit it freely; it is yours.
- `.test-brief/deviations.json` from `testbrief/templates/deviations.json`:
  the ledger of intentional post-tag changes. Each entry needs `area`,
  `decision` and `reason`; an optional `paths` list names areas/captures the
  parity gate may skip.

The review checklist in `testbrief/templates/review-checklist.md` is for
copying into pull-request or code-review documents.

Kernel files under `.test-brief/method/`, `.test-brief/packs/` and the
`test-brief` skill are refreshed by `test-brief upgrade`. Do not edit them in
a project: put project-specific rules in `.test-brief/policy.md`, decisions
or a project skill that adds to `test-brief`.
