# fandian

An autonomous black-box exploratory tester for web apps. Each run starts a fresh instance of a project from its own
Docker image and seed, lets Claude Code use it in a headless browser from a container of its own, files what it finds as
GitHub issues in the project's repository, and destroys the instance. The tester knows what a user knows: the product's
address, its own login and mailbox, and why it came. It never sees the project's code or how the instance is set up.

A local run uses no GitHub and prints its findings as JSON instead, for a coding agent to test its own branch with.

The name is Old English _fandian_, "to try, test, explore". The command is `fand`.

A project makes itself testable with a `.fandian/` directory: [docs/TARGETS.md](docs/TARGETS.md).

## Setup

You need `uv`, Docker and git.

```
make install
cp .env.example .env
```

Then fill in `.env`:

- `FANDIAN_CLAUDE_TOKEN`: the output of `claude setup-token`. The tester runs on the plan behind it. A run is refused
  once the plan's 5-hour limit is 90% used or its weekly limit 95%: if paid overage is on, it carries a run past them at
  API rates, up to your account's spend cap.
- `FANDIAN_GITHUB_TOKEN_<OWNER>_<REPO>`, one per project, not needed for local runs: a fine-grained personal access
  token (https://github.com/settings/personal-access-tokens/new) whose repository access is only the project's
  repository and whose only permission is Issues: Read and write. A run refuses any other kind of token, and creates the
  labels it uses.

## Run

```
fand run ~/projects/example newcomer                      # a session of the newcomer persona
fand run https://github.com/owner/example newcomer        # the same, cloned from the repository
fand run ~/projects/example newcomer --check              # start the instance, print the wiring, stop
fand run ~/projects/example newcomer --charter            # show the charter the tester would get, paged
fand run ~/projects/example newcomer --focus search       # one feature only: a focus of the project's
fand run ~/projects/example newcomer --focus /tmp/x.md    # one feature only: a focus file from anywhere
fand run ~/projects/example newcomer --local --json       # no GitHub: the findings as JSON on stdout
```

The project defines the personas and focuses. A `--focus` ending in `.md` is a path, and anything else a name.

A repository is cloned into `~/.cache/fandian/` with your own git credentials, and brought up to date on each run.

A run checks the GitHub token and the Claude plan, builds the tester's image (`fandian-agent`) and one of the project
for this run alone, starts the instance on a Docker network of its own (with Mailpit, and the tester's mailbox in front
of it, when the project sends mail), waits for its health path and starts the tester. The terminal shows a short live
log. When the tester ends, or the run is interrupted, the instance, its mail, its network and its image are removed with
their data. Several runs of local checkouts may go on at once. A repository given by URL has a single clone, so start
its runs one after another.

Each run leaves `findings/run-<stamp>-<name>-<persona>[-<focus>]/`: `charter.md` (the instructions the tester was
given), its `JOURNAL.md`, `evidence/` and `issues/` (the findings' drafts), the browser's snapshots, Claude Code's
`transcript/` and final `result.json`, and `instance.log`, the instance's own output. A run that files issues also
leaves its `SUMMARY.md`. Screenshots stay there: an issue names them, since GitHub takes no attachments through its API.

## Findings

Findings are issues labelled `fandian`, with `persona:*`, `severity:*`, `oracle:*` (the layer of the oracle stack the
finding breaks) and `focus:*` on a focused run. Each run starts by reading the open ones and the last run records, and
ends by filing its own record as a closed `fandian-run` issue. The tester never closes a finding: it labels one it no
longer reproduces `fandian:appears-fixed`, and reopens one that breaks again. Close a finding yourself once you have
checked the fix, or let the fix's pull request close it.

## Local runs

```
fand run ~/projects/example newcomer --focus /tmp/x.md --local --json > findings.json
```

A local run neither needs nor uses a GitHub token, and its tester is told nothing of issues. `--local` and `--json` go
together. `--check` and `--charter` take `--local` alone, and show a local run's wiring and charter.

Once everything is cleaned up, stdout gets one JSON document. Everything else goes to stderr.

| Key           | What it holds                                                                 |
| ------------- | ----------------------------------------------------------------------------- |
| `findings`    | the findings, a list that may be empty                                        |
| `coverage`    | a list: each area, how deep the tester went, and what held as well as failed  |
| `limitations` | a list: what it could not test, and any evidence it names that does not exist |
| `run_dir`     | the run directory's absolute path                                             |

Each finding has:

| Key                  | What it holds                                                                   |
| -------------------- | ------------------------------------------------------------------------------- |
| `title`              | the defect in one line                                                          |
| `severity`           | `blocker`, `major`, `minor` or `cosmetic`                                       |
| `oracle`, `basis`    | the layer of the oracle stack, and the claim or rule the defect breaks          |
| `area`               | the page's path                                                                 |
| `preconditions`      | what to set up first                                                            |
| `steps`              | a list                                                                          |
| `expected`, `actual` | what should happen, and what does                                               |
| `evidence`           | a list of absolute paths to files in the run directory                          |
| `security`           | `true` for a security weakness or exposed secret: keep it out of a public issue |

The exit code says what happened:

| Code | Meaning                                                                                                                                            |
| ---- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0    | The findings are on stdout.                                                                                                                        |
| 1    | The run failed or was stopped. Stdout is empty. Stderr has the reason and, once there is one, the run directory, where `issues/` holds the drafts. |
| 2    | The command line is wrong.                                                                                                                         |
| 3    | The Claude plan is too close to its limit to start a run. Nothing was started.                                                                     |

## What is here

- `charter/`: the tester's instructions, composed on the host with the project's profile, persona and focus, and mounted
  read-only into its container.
- `Dockerfile`, `entrypoint.sh`, `progress.jq`: the tester's container and its live log.
- `src/fandian/`: the `fand` command, and `mailbox.py`, the tester's mailbox, which runs from the tester's image.
  `make check` lints, type-checks and tests them.
