"""The result of a local run: the findings Claude gives as its structured output. SCHEMA is the
one definition of its shape: Claude Code gets it as `--json-schema`, and `read` checks the result
against it again on the host."""

import json
from pathlib import Path

from .github import ORACLES, SEVERITIES

# Claude's final `result` event, which the entrypoint leaves in the run directory.
FILE = "result.json"

_TEXT = {"type": "string"}
_TEXTS = {"type": "array", "items": _TEXT}


def _object(properties: dict[str, dict]) -> dict:
    """An object with all of these keys and no other."""
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


SCHEMA = _object(
    {
        "findings": {
            "type": "array",
            "items": _object(
                {
                    "title": _TEXT,
                    "severity": {"type": "string", "enum": list(SEVERITIES)},
                    "oracle": {"type": "string", "enum": list(ORACLES)},
                    "basis": _TEXT,
                    "area": _TEXT,
                    "preconditions": _TEXT,
                    "steps": _TEXTS,
                    "expected": _TEXT,
                    "actual": _TEXT,
                    "evidence": _TEXTS,
                    "security": {"type": "boolean"},
                }
            ),
        },
        "coverage": _TEXTS,
        "limitations": _TEXTS,
    }
)

_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool}


class ResultError(Exception):
    pass


def read(run_dir: Path) -> dict:
    """The run's findings, coverage and limitations, with each evidence name turned into the
    file's absolute path, and the run directory as `run_dir`. ResultError when the session ended
    in an error or its result does not match SCHEMA.

    Claude ends without a structured output as a "success" too, and with exit code 0."""
    path = run_dir / FILE
    try:
        event = json.loads(path.read_text())
    except (OSError, ValueError) as e:
        raise ResultError(f"The tester left no readable result ({e}).") from None
    if event["is_error"] or "structured_output" not in event:
        raise ResultError(
            f"The tester ended without findings to give ({event['subtype']}): "
            f"{event.get('result') or event.get('errors')}"[:600]
        )

    found = event["structured_output"]
    problem = _mismatch(found, SCHEMA, "result")
    if problem is not None:
        raise ResultError(f"The tester's result is not valid: {problem}.")

    _locate_evidence(found, run_dir)
    return found | {"run_dir": str(run_dir)}


def _mismatch(value: object, schema: dict, where: str) -> str | None:
    """The first way `value` differs from `schema`, of the keywords SCHEMA uses; None when it
    matches."""
    if not isinstance(value, _TYPES[schema["type"]]):
        return f"{where} is not of type {schema['type']}"
    if "enum" in schema and value not in schema["enum"]:
        return f"{where} is {value!r}, not one of {', '.join(schema['enum'])}"

    parts = []
    if isinstance(value, dict):
        properties = schema["properties"]
        if value.keys() != properties.keys():
            return f"{where} has the keys {', '.join(value)}, not {', '.join(properties)}"
        parts = [(value[key], properties[key], f"{where}.{key}") for key in properties]
    elif isinstance(value, list):
        parts = [(item, schema["items"], f"{where}[{i}]") for i, item in enumerate(value)]
    return next((problem for part in parts if (problem := _mismatch(*part))), None)


def _locate_evidence(found: dict, run_dir: Path) -> None:
    """Turn the findings' evidence names into paths. The names come from a model that has read
    untrusted pages, so they are only looked up among the regular files of the run's evidence
    directory, no link among them. A name that is not there is left out, and the limitations say
    so: the finding stands without it."""
    evidence = run_dir.resolve() / "evidence"
    files = {
        str(path.relative_to(evidence)): str(path)
        for path in evidence.rglob("*")
        if path.is_file() and path.resolve() == path
    }
    for finding in found["findings"]:
        found["limitations"] += [
            f"The finding {finding['title']!r} names {name!r} as evidence, "
            "which is not a file in the run's evidence directory."
            for name in finding["evidence"]
            if name not in files
        ]
        finding["evidence"] = [files[name] for name in finding["evidence"] if name in files]
