# Working on test-brief

Write everything here as if it were public: code, tests, the method, the
packs and commit messages alike.

- test-brief is a generic tool. Describe a rule by what it does, never by
  whose project it is for or where it was learned.
- Nothing comes in from another repository: no names from it, no paths,
  classes, tags or tickets, no counts that describe it, none of its domain's
  words. A lesson says what went wrong and what to do instead.
- Keep the core standard library only, Python 3.9+.
- The method lives under `testbrief/method/`, platform packs under
  `testbrief/packs/`, the agent skill under `testbrief/skills/`, starting
  files under `testbrief/templates/`.
- A pack names the method principle it serves, `(T-NN)`, and says only what
  the platform adds. Never renumber an id: projects cite them.
- Never write over a project's own docs, config, deviations, allowlists or
  baseline artifacts. The kernel owns `.test-brief/method/`,
  `.test-brief/packs/`, the `test-brief` skill and `.test-brief/manifest.json`.
- Run `python3 -m unittest discover -s tests -t .` before saying a change is
  done.
