import json

import pytest
from conftest import a_result, result_event

from fandian import result


@pytest.fixture
def run_dir(tmp_path):
    """A run's directory with one screenshot among its evidence."""
    path = tmp_path / "run-x"
    (path / "evidence").mkdir(parents=True)
    (path / "evidence" / "cleared.png").write_bytes(b"png")
    return path


def leave(run_dir, event) -> None:
    (run_dir / result.FILE).write_text(json.dumps(event))


def test_a_valid_result_gets_absolute_evidence_paths_and_the_run_directory(run_dir):
    leave(run_dir, result_event())

    expected = a_result(evidence=[str(run_dir / "evidence" / "cleared.png")])
    assert result.read(run_dir) == expected | {"run_dir": str(run_dir)}


def test_a_run_that_found_nothing_is_valid(run_dir):
    nothing = {"findings": [], "coverage": ["Projects: deep"], "limitations": []}
    leave(run_dir, result_event(structured_output=nothing))

    assert result.read(run_dir)["findings"] == []


@pytest.mark.parametrize(
    ("event", "message"),
    [
        # What Claude Code ends with, at exit code 0, when no output matched the schema.
        (
            {"subtype": "success", "is_error": False, "result": "I cannot."},
            r"\(success\): I cannot\.",
        ),
        (result_event(is_error=True, result="API Error: 429"), "API Error: 429"),
        (
            {
                "subtype": "error_max_structured_output_retries",
                "is_error": True,
                "errors": ["no valid output"],
            },
            r"error_max_structured_output_retries\): \['no valid output'\]",
        ),
    ],
)
def test_a_session_that_ended_without_a_result_fails(run_dir, event, message):
    leave(run_dir, event)

    with pytest.raises(result.ResultError, match=message):
        result.read(run_dir)


@pytest.mark.parametrize("text", [None, "", '{"cut'])
def test_a_missing_or_unreadable_result_fails(run_dir, text):
    if text is not None:
        (run_dir / result.FILE).write_text(text)

    with pytest.raises(result.ResultError, match="no readable result"):
        result.read(run_dir)


def without(key: str) -> dict:
    found = a_result()
    del found["findings"][0][key]
    return found


@pytest.mark.parametrize(
    ("output", "message"),
    [
        (without("basis"), r"result\.findings\[0\] has the keys"),
        (a_result(extra="x"), r"result\.findings\[0\] has the keys"),
        (a_result() | {"extra": []}, "result has the keys"),
        (a_result(severity="critical"), "severity is 'critical', not one of blocker, major"),
        (a_result(oracle="hunch"), "oracle is 'hunch'"),
        (a_result(security="yes"), "security is not of type boolean"),
        (a_result(steps="Open it."), "steps is not of type array"),
        (a_result(evidence=[1]), r"evidence\[0\] is not of type string"),
        ([], "result is not of type object"),
        (None, "result is not of type object"),
    ],
)
def test_a_result_that_does_not_match_the_schema_fails(run_dir, output, message):
    """Whatever Claude claims: the event itself says success."""
    leave(run_dir, result_event(structured_output=output))

    with pytest.raises(result.ResultError, match=message):
        result.read(run_dir)


@pytest.mark.parametrize(
    "name", ["gone.png", "", ".", "../journal.md", "link.png", "linked/journal.md", "a\0b"]
)
def test_evidence_that_is_no_file_of_the_evidence_directory_is_left_out_and_said_so(run_dir, name):
    """The finding stands, and none of its paths leads outside the run's evidence."""
    (run_dir / "journal.md").write_text("journal")
    (run_dir / "evidence" / "link.png").symlink_to(run_dir / "journal.md")
    (run_dir / "evidence" / "linked").symlink_to(run_dir)
    leave(run_dir, result_event(structured_output=a_result(evidence=["cleared.png", name])))

    found = result.read(run_dir)

    assert found["findings"][0]["evidence"] == [str(run_dir / "evidence" / "cleared.png")]
    [limitation] = found["limitations"]
    assert f"names {name!r} as evidence" in limitation


def test_an_absolute_evidence_path_is_left_out(run_dir):
    leave(run_dir, result_event(structured_output=a_result(evidence=["/etc/passwd"])))

    assert result.read(run_dir)["findings"][0]["evidence"] == []


def test_an_evidence_directory_replaced_by_a_link_gives_no_path(run_dir, tmp_path):
    (run_dir / "evidence").rename(tmp_path / "elsewhere")
    (run_dir / "evidence").symlink_to(tmp_path / "elsewhere")
    leave(run_dir, result_event())

    assert result.read(run_dir)["findings"][0]["evidence"] == []
