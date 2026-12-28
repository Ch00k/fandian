import re
from dataclasses import replace

from fandian import charter, persona, result, target
from fandian.github import ORACLES, SEVERITIES


def sections(text: str) -> list[str]:
    """The charter's own top-level parts: its title and each section named in capitals."""
    named = (
        "## MAILBOX",
        "## Reporting",
        "## WHY YOU ARE HERE",
        "## PERSONA",
        "## FOCUS",
    )
    return [line for line in text.splitlines() if line.startswith("# ") or line.startswith(named)]


def test_the_charter_runs_core_mailbox_reporting_motive_persona_focus(project):
    loaded = target.load(str(project))
    focus = target.Focus("search", "## FOCUS: search\n")

    composed = charter.compose(loaded, persona.load(loaded, "newcomer"), focus, local=False)

    assert sections(composed) == [
        "# Exploratory test charter",
        "## MAILBOX",
        "## Reporting",
        "## WHY YOU ARE HERE",
        "## PERSONA: newcomer",
        "## FOCUS: search",
    ]
    assert "You keep examples" in composed
    assert "+++" not in composed


def test_without_mail_or_an_account_the_charter_has_no_mailbox_section(project):
    loaded = target.load(str(project))
    newcomer = persona.load(loaded, "newcomer")

    for target_, persona_ in [
        (replace(loaded, mail=None), newcomer),
        (loaded, replace(newcomer, account=None)),
    ]:
        assert sections(charter.compose(target_, persona_, None, local=False))[1:2] == [
            "## Reporting"
        ]


def test_the_mailbox_section_names_the_addresses_that_exist_when_the_profile_limits_them(project):
    """With allowed_recipients, the tester learns that only matching addresses receive mail and any
    other bounces; without it, every address receives mail and the section says nothing of it."""
    loaded = target.load(str(project))
    newcomer = persona.load(loaded, "newcomer")

    limited = charter.compose(loaded, newcomer, None, local=False)
    unlimited = charter.compose(
        replace(loaded, mail=target.Mail(None)), newcomer, None, local=False
    )

    assert "Only addresses matching the pattern `@example\\.[a-z]+$` exist" in limited
    assert "bounces" not in unlimited


def test_each_mode_reads_only_where_its_own_findings_go(project):
    loaded = target.load(str(project))
    newcomer = persona.load(loaded, "newcomer")

    local = charter.compose(loaded, newcomer, None, local=True)
    github = charter.compose(loaded, newcomer, None, local=False)

    for text in (local, github):
        assert "### What a finding says" in text
    assert "`gh`" in github and "$GH_REPO" in github and "structured output" not in github
    assert "structured output" in local
    # The drafts' directory is the one place a local tester reads the word.
    without_drafts = local.replace("`issues/`", "")
    for foreign in ("issue", "github", "gh ", "gh_", "repo", "labelled", "fandian", "summary.md"):
        assert foreign not in without_drafts.lower().replace("report", "")


def test_the_local_charter_describes_every_field_of_a_finding():
    text = "".join(
        (charter.SECTIONS / name).read_text() for name in ("reporting.md", "reporting-local.md")
    ).lower()

    finding = result.SCHEMA["properties"]["findings"]["items"]
    for field in [*result.SCHEMA["properties"], *finding["properties"]]:
        assert field in text


def test_the_core_defines_every_severity_and_oracle():
    core = (charter.SECTIONS / "core.md").read_text()

    assert re.findall(r"^\| `(\w+)`", core, re.MULTILINE) == list(ORACLES)
    assert re.findall(r"^- `(\w+)` - ", core, re.MULTILINE) == list(SEVERITIES)


def test_the_charter_tells_nothing_of_how_the_product_is_set_up(project):
    """The profile's header is fandian's: its accounts, command and mail settings never reach the
    tester."""
    loaded = target.load(str(project))

    composed = charter.compose(loaded, persona.load(loaded, "newcomer"), None, local=False)

    for internal in (
        "dev@example.com",
        "devpassword",
        "seed && serve",
        "mailpit",
        "SMTP_HOST",
        "Mailpit",
    ):
        assert internal not in composed
