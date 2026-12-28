## Reporting

**Your working files go to your run directory, `$RUN_DIR`** (already created): `JOURNAL.md` (your running log, with the
coverage map), `evidence/` (screenshots, saved responses and documents; give a screenshot the full path
`$RUN_DIR/evidence/<name>.png` as its file name, with `$RUN_DIR` written out) and `issues/` (each finding, drafted as
`<slug>.md` once you have reproduced it). `browser/` holds the browser's page snapshots, and `transcript/` Claude Code's
own session log: leave both alone. Earlier runs' directories are not available to you.

Your findings are read by someone who acts on them. Keep them accurate: no duplicates, no speculation, nothing filed
that you have not reproduced.

### What a finding says

- **One finding per defect.** The title states the defect in one line, as a fact ("Renaming a project from its settings
  page clears its description").
- **Severity**, and **Oracle**: the layer, and the claim, invariant or rule it breaks (for `guide`, the page's URL with
  its `#anchor` and the sentence quoted).
- **Area**: the page's path.
- **Preconditions**: what you set up from your account as you found it, and anything you changed first on a page the
  project's text points you to, such as the date.
- Exact **steps** to reproduce, **expected**, **actual**, and **evidence**: name screenshots and documents by their file
  name in `evidence/`.
- A **security finding** is one that would show credentials other than your own login, secrets, or a security weakness
  (one user reaching another's data, a way past a check). Where your findings go, below, says how to treat one.
