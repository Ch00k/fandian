import subprocess
from dataclasses import replace

import pytest

from fandian import instance, target


@pytest.fixture
def example(project):
    return target.load(str(project))


def test_the_instance_runs_on_the_runs_network_with_its_profiles_environment(example):
    argv = instance.instance_argv(example, "fandian-x")

    assert argv[argv.index("--name") + 1] == "fandian-x-instance"
    assert argv[argv.index("--network") + 1] == "fandian-x"
    assert argv[argv.index("--label") + 1] == "fandian.run=fandian-x"
    assert "SMTP_HOST=mailpit" in argv
    assert "-p" not in argv
    image = argv.index("fandian-x-target:latest")
    assert tuple(argv[image + 1 :]) == example.instance.command


def test_mailpit_answers_as_mailpit_and_refuses_what_the_allow_list_does_not_match(example):
    argv = instance.mailpit_argv(example, "fandian-x")

    assert argv[argv.index("--network-alias") + 1] == "mailpit"
    assert r"MP_SMTP_ALLOWED_RECIPIENTS=@example\.[a-z]+$" in argv
    assert argv[-1] == instance.MAILPIT_IMAGE


def test_mailpit_without_an_allow_list_takes_every_recipient(example):
    argv = instance.mailpit_argv(replace(example, mail=target.Mail(None)), "fandian-x")

    assert not any(arg.startswith("MP_SMTP_ALLOWED_RECIPIENTS") for arg in argv)


def test_a_probe_runs_unprivileged_in_the_agents_image():
    argv = instance.probe_argv("container:fandian-x-instance", "curl -fsS http://localhost/")

    assert argv[argv.index("--network") + 1] == "container:fandian-x-instance"
    assert argv[argv.index("--cap-drop") + 1] == "ALL"
    assert argv[-4:] == [instance.AGENT_IMAGE, "bash", "-c", "curl -fsS http://localhost/"]


def test_the_mailbox_serves_one_address_unprivileged_from_the_testers_image():
    argv = instance.mailbox_argv("fandian-x", "new@example.com")

    assert argv[argv.index("--network") + 1] == "fandian-x"
    assert argv[argv.index("--network-alias") + 1] == "mailbox"
    assert argv[argv.index("--cap-drop") + 1] == "ALL"
    assert "ADDRESS=new@example.com" in argv
    assert "MAILPIT_URL=http://mailpit:8025" in argv
    assert argv[-3:] == [instance.AGENT_IMAGE, "python3", "/opt/mailbox.py"]


def test_a_run_whose_image_does_not_build_only_removes_what_it_made(example, monkeypatch, tmp_path):
    calls = []

    def docker(argv, **_):
        calls.append(argv[1:])
        return subprocess.CompletedProcess(argv, int(argv[1] == "build"), stdout="", stderr="")

    monkeypatch.setattr(instance.subprocess, "run", docker)
    with (
        pytest.raises(instance.InstanceError, match="did not build"),
        instance.started(example, "fandian-x", None, tmp_path / "instance.log"),
    ):
        pass

    assert calls[-2:] == [
        ["network", "rm", "fandian-x"],
        ["image", "rm", "fandian-x-target:latest"],
    ]
    assert not (tmp_path / "instance.log").exists()
