"""`fand run --local --json` from the command line to its output and exit code. Everything runs but
Docker and the network: a shell script stands in for the tester's container."""

import json
import os
import shlex
import signal
import sys
from contextlib import contextmanager

import pytest
from conftest import a_result, result_event

from fandian import claude, github, instance, main, run


class Host:
    """The command as an agent calls it, the tester's container being the shell script `tester`,
    run in the run's directory."""

    def __init__(self, project, monkeypatch, capfd):
        self.project = project
        self.monkeypatch = monkeypatch
        self.capfd = capfd
        self.passed: list[str] = []
        self.events: list[str] = []

    def fand(self, tester: str, *options: str) -> tuple[object, str, str]:
        """The exit code, stdout and stderr."""

        def argv(names, _run, _charter, run_dir, *, tty):
            self.passed = names
            return ["sh", "-c", f"cd {shlex.quote(str(run_dir or '.'))}\n{tester}"]

        self.monkeypatch.setattr(run, "agent_argv", argv)
        command = ["fand", "run", str(self.project), "newcomer", *options]
        self.monkeypatch.setattr(sys, "argv", command)
        code: object = 0
        try:
            main.main()
        except SystemExit as stopped:
            code = stopped.code
            # As the interpreter does with it.
            if isinstance(code, str):
                print(code, file=sys.stderr)
                code = 1
        out, err = self.capfd.readouterr()
        return code, out, err


@pytest.fixture
def host(project, tmp_path, monkeypatch, env_file, capfd):
    host = Host(project, monkeypatch, capfd)

    @contextmanager
    def started(*_args):
        try:
            yield "instance"
        finally:
            host.events.append("cleaned up")

    monkeypatch.setattr(run, "REPO", tmp_path)
    monkeypatch.setattr(instance, "build", lambda *_args: None)
    monkeypatch.setattr(instance, "started", started)
    monkeypatch.setattr(claude, "latest_version", lambda: "latest")
    monkeypatch.setattr(claude, "model_choice", dict)
    monkeypatch.setattr(claude, "check_plan", lambda _token: None)
    monkeypatch.setattr(github, "call", no_github)
    handlers = {signum: signal.getsignal(signum) for signum in (signal.SIGTERM, signal.SIGHUP)}
    yield host
    for signum, handler in handlers.items():
        signal.signal(signum, handler)


def no_github(*_args, **_kwargs):
    raise AssertionError("a local run called GitHub")


def leaving(event: dict) -> str:
    """A tester that writes to both its outputs and leaves `event` as its result."""
    return (
        "echo progress; echo trouble >&2; mkdir evidence; echo png > evidence/cleared.png\n"
        f"echo {shlex.quote(json.dumps(event))} > result.json"
    )


LOCAL = ("--local", "--json")


def test_the_findings_are_all_there_is_on_stdout(host, tmp_path):
    code, out, err = host.fand(leaving(result_event()), *LOCAL)

    assert code == 0
    found = json.loads(out)
    [run_dir] = (tmp_path / "findings").iterdir()
    evidence = str(run_dir / "evidence" / "cleared.png")
    assert found == a_result(evidence=[evidence]) | {"run_dir": str(run_dir)}
    assert "progress\n" in err and "trouble\n" in err
    assert f"Run directory: {run_dir}\n" in err


def test_the_findings_are_printed_after_the_clean_up(host, monkeypatch):
    def printing(*_args, **_kwargs):
        host.events.append("printed")

    monkeypatch.setattr(main, "print", printing, raising=False)

    host.fand(leaving(result_event()), *LOCAL)

    assert host.events == ["cleaned up", "printed"]


def test_no_github_setting_reaches_the_container(host, monkeypatch):
    monkeypatch.setenv("FANDIAN_GITHUB_TOKEN_OWNER_EXAMPLE_APP", "github_pat_test")

    host.fand(leaving(result_event()), *LOCAL)

    assert "RESULT_SCHEMA" in host.passed
    assert not [name for name in host.passed if name.startswith(("GH_", "REPO"))]


@pytest.mark.parametrize(
    ("tester", "reason"),
    [
        ("exit 3", "container exited with 3"),
        (leaving(result_event()) + "\nexit 1", "container exited with 1"),
        ("true", "no readable result"),
        (leaving(result_event(structured_output={})), "result is not valid"),
        (f"kill -TERM {os.getpid()}; sleep 5", "Stopped by SIGTERM"),
        (f"kill -HUP {os.getpid()}; sleep 5", "Stopped by SIGHUP"),
        (f"kill -INT {os.getpid()}; sleep 5", "Stopped."),
    ],
)
def test_a_failed_run_exits_1_with_only_its_directory_to_go_by(host, tmp_path, tester, reason):
    code, out, err = host.fand(tester, *LOCAL)

    assert (code, out) == (1, "")
    assert reason in err
    [run_dir] = (tmp_path / "findings").iterdir()
    assert f"Run directory: {run_dir}\n" in err
    assert host.events == ["cleaned up"]


def test_an_instance_that_does_not_start_leaves_the_run_directory_on_stderr(host, monkeypatch):
    @contextmanager
    def broken(*_args):
        raise instance.InstanceError("The instance stopped.")
        yield

    monkeypatch.setattr(instance, "started", broken)

    code, out, err = host.fand("true", *LOCAL)

    assert (code, out) == (1, "")
    assert "Run directory: " in err and "The instance stopped." in err


@pytest.mark.parametrize(
    ("problem", "expected"),
    [(claude.PlanLimit("at its limit"), 3), (claude.PlanError("rate limited"), 1)],
)
def test_only_the_plans_limit_exits_3(host, tmp_path, monkeypatch, problem, expected):
    def refuse(_token):
        raise problem

    monkeypatch.setattr(claude, "check_plan", refuse)

    code, out, err = host.fand("true", *LOCAL)

    assert (code, out, err) == (expected, "", f"{problem}\n")
    assert not (tmp_path / "findings").exists()


def test_a_local_check_uses_no_github_and_leaves_nothing(host, tmp_path):
    code, out, _err = host.fand("echo wiring", "--local", "--check")

    assert (code, out) == (0, "wiring\n")
    assert "RESULT_SCHEMA" in host.passed
    assert not (tmp_path / "findings").exists()


def test_a_run_that_files_issues_prints_on_stdout_and_keeps_the_containers_code(host, monkeypatch):
    monkeypatch.setattr(github, "check", lambda *_args: "private")

    code, out, _err = host.fand("echo progress; exit 5")

    assert code == 5
    assert out.startswith("progress\n") and "Run directory: " in out
    assert {"GH_REPO", "GH_TOKEN", "REPO_VISIBILITY"} <= set(host.passed)
    assert "RESULT_SCHEMA" not in host.passed
