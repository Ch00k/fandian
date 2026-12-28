import sys

import pytest
from conftest import FOCUS, write

from fandian import main


def no_run(*_args, **_kwargs):
    raise AssertionError("--charter started a run")


@pytest.mark.parametrize("focus", ["search", "elsewhere/search.md"])
def test_charter_shows_the_composed_charter_and_starts_no_run(
    project, tmp_path, monkeypatch, capsys, focus
):
    """Without a terminal the pager prints the charter as it is. The focus reaches it whether it is
    named or given as a path."""
    write(project, "focus/search.md", FOCUS)
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "search.md").write_text(FOCUS)
    monkeypatch.chdir(tmp_path)
    argv = ["fand", "run", str(project), "newcomer", "--charter", "--focus", focus]
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.setattr(main, "run", no_run)

    main.main()

    shown = capsys.readouterr().out
    assert shown.startswith("# Exploratory test charter\n")
    assert "## PERSONA: newcomer" in shown
    assert "## FOCUS: search" in shown
    assert "+++" not in shown
