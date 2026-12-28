"""The personas a target defines, one file each: .fandian/personas/<name>.md. The header wires the
persona:

    enabled       true or false; a persona switched off is refused by `run`
    account       optional; the key in the target's [accounts] it signs in with. `run` refuses a
                  target that has no such account. Without one, the persona starts signed out.

The text below the header is its section of the agent's charter.
"""

from dataclasses import dataclass

from . import header
from .target import Target

_KEYS = {"enabled": bool}
_OPTIONAL_KEYS = {"account": str}


@dataclass(frozen=True)
class Persona:
    name: str
    enabled: bool
    account: str | None
    body: str


def load(target: Target, name: str) -> Persona:
    directory = target.personas_directory()
    found = {path.stem: path for path in directory.glob("*.md")}
    if name not in found:
        raise header.HeaderError(
            f"{directory} has no persona {name!r}; there are: {', '.join(sorted(found)) or 'none'}"
        )

    path = found[name]
    values = header.read(path)
    header.check_keys(path, values, _KEYS, _OPTIONAL_KEYS)
    return Persona(name, values["enabled"], values.get("account"), header.body(path))
