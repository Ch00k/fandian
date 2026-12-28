"""entrypoint.sh run by bash itself, with its fixed paths moved into the test's directory and
scripts in place of claude and curl."""

import json
import os
import subprocess

import pytest
from conftest import result_event

from fandian.env import REPO


@pytest.fixture
def entrypoint(tmp_path):
    """Runs the entrypoint with `claude` as the session's shell script, and returns the finished
    process. The arguments Claude got are in tmp_path/args, one per line."""
    run_dir = tmp_path / "run-x"
    script = (REPO / "entrypoint.sh").read_text()
    script = script.replace("/work/", f"{tmp_path}/").replace("/opt/", f"{REPO}/")
    commands = tmp_path / "bin"
    commands.mkdir()

    def command(name: str, text: str) -> None:
        (commands / name).write_text(f"#!/bin/sh\n{text}\n")
        (commands / name).chmod(0o755)

    def run(claude: str, **settings: str) -> subprocess.CompletedProcess[str]:
        command("curl", "exit 0")
        command(
            "claude",
            'if [ "$1" = auth ]; then echo \'{"authMethod": "oauth_token"}\'; exit; fi\n'
            f"printf '%s\\n' \"$@\" > {tmp_path}/args\n{claude}",
        )
        passed = {
            "PATH": f"{commands}:{os.environ['PATH']}",
            "TMPDIR": str(tmp_path),
            "TARGET": "example",
            "PERSONA": "newcomer",
            "BASE_URL": "http://localhost:8000",
            "RUN_DIR": str(run_dir),
        }
        return subprocess.run(
            ["bash", "-c", script], env=passed | settings, capture_output=True, text=True
        )

    return run


def saying(*events: dict) -> str:
    lines = "\n".join(json.dumps(event) for event in events)
    return f"cat <<'EVENTS'\n{lines}\nEVENTS"


LAST = result_event(num_turns=9, duration_ms=60_000)
LOCAL = {"RESULT_SCHEMA": '{"type": "object"}'}
GITHUB = {"GH_REPO": "owner/example", "REPO_VISIBILITY": "private"}


def test_the_last_result_event_is_kept_whole_and_shown_as_a_line(entrypoint, tmp_path):
    """A background command that ends late starts another turn, with a result of its own."""
    first = LAST | {"structured_output": {}}

    done = entrypoint(saying({"type": "system"}, first, {"type": "system"}, LAST), **LOCAL)

    assert (done.returncode, done.stderr) == (0, "")
    assert json.loads((tmp_path / "run-x" / "result.json").read_text()) == LAST
    assert "--- success: 9 turns in 1 min" in done.stdout


def test_a_late_turn_without_findings_does_not_replace_them(entrypoint, tmp_path):
    late = {key: value for key, value in LAST.items() if key != "structured_output"}

    assert entrypoint(saying(LAST, late), **LOCAL).returncode == 0

    assert json.loads((tmp_path / "run-x" / "result.json").read_text()) == LAST


def test_a_failing_session_is_not_hidden_and_keeps_its_result(entrypoint, tmp_path):
    failed = LAST | {"is_error": True}

    done = entrypoint(saying(failed) + "\nexit 1", **LOCAL)

    assert done.returncode == 1
    assert json.loads((tmp_path / "run-x" / "result.json").read_text()) == failed


def test_a_session_that_dies_leaves_an_empty_result(entrypoint, tmp_path):
    done = entrypoint("kill -KILL $$", **LOCAL)

    assert done.returncode == 137
    assert (tmp_path / "run-x" / "result.json").read_text() == ""


def test_a_failure_behind_claude_in_the_pipeline_is_not_hidden(entrypoint):
    """The log cannot show this event, though Claude itself exits with 0."""
    done = entrypoint(saying(LAST | {"duration_ms": None}), **LOCAL)

    assert done.returncode != 0
    assert "jq: error" in done.stderr


@pytest.mark.parametrize(
    ("settings", "own", "foreign"),
    [
        (LOCAL, ["--json-schema", '{"type": "object"}', "structured output"], ["GitHub"]),
        (GITHUB, ["GitHub issues in owner/example"], ["--json-schema", "structured output"]),
    ],
)
def test_claude_is_told_where_its_modes_findings_go(entrypoint, tmp_path, settings, own, foreign):
    assert entrypoint(saying(LAST), **settings).returncode == 0

    args = (tmp_path / "args").read_text()
    for text in own:
        assert text in args
    for text in foreign:
        assert text not in args
