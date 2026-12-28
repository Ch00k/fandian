import os
import signal
from pathlib import Path

import pytest

from fandian import env

PROFILE = """\
+++
repo = "owner/Example.app"

[instance]
command = "sh -c 'seed && serve'"
port = 8000
health = "/health/"

[instance.env]
SMTP_HOST = "mailpit"

[mail]
allowed_recipients = '@example\\.[a-z]+$'

[accounts]
user = { email = "dev@example.com", password = "devpassword" }
empty = { email = "new@example.com", password = "devpassword" }
+++

You keep examples, and came here to keep them in one place.
"""

NEWCOMER = """\
+++
enabled = true
account = "empty"
+++

## PERSONA: newcomer

You have just signed up.
"""

FOCUS = """\
+++
personas = ["newcomer"]
+++

## FOCUS: search
"""


@pytest.fixture(autouse=True)
def signal_handlers():
    """Puts back the handlers main() replaces, so that pytest can still be stopped."""
    handlers = {signum: signal.getsignal(signum) for signum in (signal.SIGTERM, signal.SIGHUP)}
    yield
    for signum, handler in handlers.items():
        signal.signal(signum, handler)


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    """An .env of the test's own (not yet created), with no FANDIAN_ setting in the environment
    to override it."""
    for name in list(os.environ):
        if name.startswith(env.PREFIX):
            monkeypatch.delenv(name)
    path = tmp_path / ".env"
    monkeypatch.setattr(env, "ENV_FILE", path)
    return path


@pytest.fixture
def project(tmp_path) -> Path:
    """A checkout made testable: a Dockerfile, and a .fandian/ holding a profile with mail
    and a persona."""
    root = tmp_path / "example"
    root.mkdir()
    (root / "Dockerfile").write_text("FROM scratch\n")
    write(root, "profile.md", PROFILE)
    write(root, "personas/newcomer.md", NEWCOMER)
    return root


def write(project: Path, relative: str, text: str) -> None:
    path = project / ".fandian" / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def a_result(**changes) -> dict:
    """A structured output as the schema asks for it, with one finding changed as given."""
    finding = {
        "title": "Renaming a project clears its description",
        "severity": "major",
        "oracle": "invariants",
        "basis": "An edit changes only what was edited.",
        "area": "/projects/1/settings",
        "preconditions": "A project with a description.",
        "steps": ["Open the project's settings.", "Change its name and save."],
        "expected": "The description is unchanged.",
        "actual": "The description is empty.",
        "evidence": ["cleared.png"],
        "security": False,
    }
    return {"findings": [finding | changes], "coverage": ["Projects: deep"], "limitations": []}


def result_event(**changes) -> dict:
    """Claude's final `result` event, cut down to what matters here, changed as given."""
    event = {"type": "result", "subtype": "success", "is_error": False, "result": "Done."}
    return event | {"structured_output": a_result()} | changes
