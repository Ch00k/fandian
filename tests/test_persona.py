import pytest

from fandian import persona, target
from fandian.header import HeaderError


def test_a_persona_loads_from_the_project_with_its_body(project):
    assert persona.load(target.load(str(project)), "newcomer") == persona.Persona(
        "newcomer",
        enabled=True,
        account="empty",
        body="## PERSONA: newcomer\n\nYou have just signed up.\n",
    )


def test_an_unknown_persona_is_refused_with_the_ones_there_are(project):
    with pytest.raises(HeaderError, match="no persona 'nobody'; there are: newcomer"):
        persona.load(target.load(str(project)), "nobody")


def test_a_project_without_personas_has_none_to_run(project):
    (project / ".fandian" / "personas" / "newcomer.md").unlink()

    with pytest.raises(HeaderError, match="no persona 'newcomer'; there are: none"):
        persona.load(target.load(str(project)), "newcomer")
