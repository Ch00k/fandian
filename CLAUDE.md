# fandian

A generic, autonomous black-box exploratory tester for web apps: Claude Code in Docker uses a fresh, seeded local
instance of a project and files findings as GitHub issues in the project's repository, or prints them as JSON in a local
run (`--local --json`), whose stdout and exit codes agents rely on. The command is `fand`. Usage: README.md. Design and
decisions: docs/PLAN.md (kept local, not committed). The convention a project follows: docs/TARGETS.md.

## Project lifecycle

**Alpha (0.0.x), single user (only me).** Breaking changes are fine; no backward compatibility, no migrations.

## Rules

- The repository is public, and names no project it tests and nothing of my employers'. Everything about one project
  lives in that project's `.fandian/`.
- The tester knows what a user knows. It never sees a project's code (only `.fandian/` is read, on the host, and the
  checkout is never mounted), nor how the instance is set up: of the profile, only its body reaches the tester.

## Layout

- `src/fandian/` - the `fand` command, run on the host. Python, standard library only; `make check` lints, type-checks
  and tests it (`tests/`). It composes the charter (`charter.py`) and mounts it into the container. `mailbox.py`, the
  tester's mailbox in front of Mailpit, is copied into the tester's image and run from it in a container of its own.
  `result.py` has the one definition of a local run's findings, used for Claude's `--json-schema` and the host's check.
- `Dockerfile`, `entrypoint.sh`, `progress.jq` - the tester's container: the entrypoint launches Claude, whose output
  `progress.jq` cuts down to the live log.
- `charter/` - the charter's generic sections: how to test and how to report. `reporting.md` is shared, and of
  `reporting-github.md` and `reporting-local.md` a run gets one: neither mode's charter mentions the other. Text that
  would differ between two projects belongs to the project: its profile's body, personas and focuses, whose TOML headers
  are left out of the charter.
