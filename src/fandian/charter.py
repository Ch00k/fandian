"""The tester's charter, composed on the host from fandian's sections and the project's text, in
this order: core, mailbox (when the persona has one), reporting; then why the user is there (the
profile's body), the persona and the focus. Reporting is what every run shares, then where this
one's findings go: GitHub issues, or the structured output of a local run. Each file's header is
left out. It reaches the container as one read-only file, so the target's checkout never does."""

from .env import REPO
from .persona import Persona
from .target import Focus, Mail, Target

SECTIONS = REPO / "charter"


def compose(target: Target, persona: Persona, focus: Focus | None, *, local: bool) -> str:
    parts = [(SECTIONS / "core.md").read_text()]
    if target.mail is not None and persona.account is not None:
        parts.append(_mailbox(target.mail))
    parts += [
        (SECTIONS / "reporting.md").read_text(),
        (SECTIONS / ("reporting-local.md" if local else "reporting-github.md")).read_text(),
        f"## WHY YOU ARE HERE\n\n{target.motive}",
        persona.body,
    ]
    if focus is not None:
        parts.append(focus.body)
    return "\n".join(part.strip() + "\n" for part in parts)


def _mailbox(mail: Mail) -> str:
    """The mailbox section, saying which addresses exist when the profile limits them: mail to any
    other bounces, and the tester would otherwise take the bounce for the product failing."""
    text = (SECTIONS / "mailbox.md").read_text()
    if mail.allowed_recipients is None:
        return text

    return text.rstrip() + (
        f"\n- Only addresses matching the pattern `{mail.allowed_recipients}` exist; you see the"
        " mail of your own only. Mail to any other address bounces, as it would to an address"
        " that does not exist. How the product handles a bounce is under test.\n"
    )
