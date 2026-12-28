"""`fand run`: check what can be checked on the host, build the agent's image, start the target's
instance and run one persona's session against it in the agent's container.

The container gets what a user would have, by the names the charter uses: the product's address,
the persona's own login and mailbox; and what reporting needs: the run directory, and either the
repository and its token or, in a local run, the schema of the result. Secrets travel in the
docker client's environment and are named with `-e NAME`, so none appears in a process listing.
"""

import datetime as dt
import json
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

from . import charter, claude, github, instance, result
from .console import working
from .env import REPO, setting
from .persona import Persona
from .target import Focus, Target


def run_stamp() -> str:
    """What tells a run from every other: when it started, and a random part for the runs started
    in the same second."""
    return f"{dt.datetime.now(dt.UTC):%Y-%m-%d-%H%M%S}-{secrets.token_hex(3)}"


def run_name(target: Target, persona: Persona, focus: Focus | None) -> str:
    """What names the run's directory after its stamp."""
    name = f"{target.name}-{persona.name}"
    return name if focus is None else f"{name}-{focus.name}"


def container_settings(target: Target, persona: Persona, focus: Focus | None) -> dict[str, str]:
    """What the agent's container receives from the target and the persona, by the names the
    entrypoint and the charter use."""
    if not persona.enabled:
        raise SystemExit(f"The {persona.name} persona is switched off (enabled = false).")

    passed = {
        "TARGET": target.name,
        "PERSONA": persona.name,
        "BASE_URL": target.base_url,
    }
    if focus is not None:
        passed["FOCUS"] = focus.name

    if persona.account is not None:
        account = target.accounts.get(persona.account)
        if account is None:
            raise SystemExit(
                f"The {persona.name} persona signs in as {persona.account!r}, which the "
                f"{target.name} profile's [accounts] lacks."
            )
        passed |= {"ACCOUNT_EMAIL": account.email, "ACCOUNT_PASSWORD": account.password}
        if target.mail is not None:
            passed["MAILBOX_URL"] = instance.MAILBOX_URL

    return passed


def repository_settings(target: Target, persona: Persona, focus: Focus | None) -> dict[str, str]:
    """What the agent's container receives to file findings with, once the token is checked and
    the labels exist."""
    token = setting(target.token_setting)
    labels = github.labels(persona.name, None if focus is None else focus.name)
    with working(f"Checking the GitHub token for {target.repo}"):
        try:
            visibility = github.check(token, target.repo, labels)
        except github.TokenError as e:
            raise SystemExit(f"FANDIAN_{target.token_setting} cannot file findings: {e}.") from None
    return {"GH_REPO": target.repo, "REPO_VISIBILITY": visibility, "GH_TOKEN": token}


def agent_argv(
    names: list[str], run: str, charter_file: Path, run_dir: Path | None, *, tty: bool
) -> list[str]:
    """The agent's `docker run` command line. Each setting is named, never given a value.

    It joins the instance's network namespace, so it reaches the instance on loopback and the
    inbox by its name, and none of the host's loopback services. It has no capabilities and cannot
    gain privileges, and of the host it sees only its charter, read-only, and this run's
    directory. Claude Code's session transcript is kept in the run directory's transcript/."""
    argv = ["docker", "run", "--rm", "-i", "--init", "--name", f"{run}-agent"]
    if tty:
        argv.append("-t")
    argv += ["--label", f"{instance.LABEL}={run}", "--network", f"container:{run}-instance"]
    argv += ["--cap-drop", "ALL", "--security-opt", "no-new-privileges"]
    argv += ["-v", f"{charter_file}:/work/CLAUDE.md:ro"]
    if run_dir is not None:
        argv += ["-v", f"{run_dir}:/work/findings/{run_dir.name}"]
        argv += ["-v", f"{run_dir / 'transcript'}:/home/node/.claude/projects"]
    for name in names:
        argv += ["-e", name]
    argv.append(instance.AGENT_IMAGE)
    return argv


def run(
    target: Target, persona: Persona, *, focus: Focus | None, check: bool, local: bool
) -> dict | None:
    """One session, or with `check` only its wiring. A local session uses no GitHub, and its
    findings are returned (result.read)."""
    passed = container_settings(target, persona, focus)
    if local:
        passed["RESULT_SCHEMA"] = json.dumps(result.SCHEMA)
    else:
        passed |= repository_settings(target, persona, focus)

    # A wiring check never starts Claude, so it needs no Claude token.
    if check:
        passed["FANDIAN_CHECK"] = "1"
    else:
        claude_token = setting("CLAUDE_TOKEN")
        with working("Checking the Claude plan"):
            claude.check_plan(claude_token)
        passed["CLAUDE_CODE_OAUTH_TOKEN"] = claude_token
    passed |= claude.model_choice()
    if sys.stdout.isatty():
        passed["FANDIAN_COLOR"] = "1"

    version = claude.latest_version()
    instance.build(instance.AGENT_IMAGE, REPO, {"CLAUDE_VERSION": version})

    stamp = run_stamp()
    run = f"fandian-{stamp}-{target.name}".lower()
    run_dir = REPO / "findings" / f"run-{stamp}-{run_name(target, persona, focus)}"
    passed["RUN_DIR"] = f"/work/findings/{run_dir.name}"
    # A wiring check writes nothing there, so it gets none. A session's is created here so it
    # belongs to the operator: docker would create it as root, and the container's user could not
    # write to it.
    if not check:
        (run_dir / "transcript").mkdir(parents=True)

    try:
        # The charter the agent was given stays with the run; a wiring check's is thrown away.
        with tempfile.TemporaryDirectory() as scratch:
            charter_file = (Path(scratch) if check else run_dir) / "charter.md"
            charter_file.write_text(charter.compose(target, persona, focus, local=local))

            mailbox = passed.get("ACCOUNT_EMAIL") if "MAILBOX_URL" in passed else None
            log = None if check else run_dir / "instance.log"
            with instance.started(target, run, mailbox, log):
                mounted = None if check else run_dir
                argv = agent_argv(list(passed), run, charter_file, mounted, tty=sys.stdin.isatty())
                # sys.stdout is stderr during a --json run, which a child does not know by itself.
                code = subprocess.run(argv, env=os.environ | passed, stdout=sys.stdout).returncode
    finally:
        if not check:
            print(f"Run directory: {run_dir}")

    if code != 0:
        # The exit codes of a local run have meanings of their own.
        raise SystemExit(f"The tester's container exited with {code}." if local else code)
    return result.read(run_dir) if local and not check else None
