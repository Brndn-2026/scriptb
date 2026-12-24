
from typing import Any

COMMANDS = {
    "print",
    "if",
    "import",
    "call",
    "repeat",
    "wait",
    "date",
    "time",
    "datetime",
    "readfile",
    "runfile",
    "writefile",
    "appendfile",
    "listdir",
    "replace",
    "contains",
    "startswith",
    "endswith",
    "concat",
}

OPERATORS = {
    "==",
    "!=",
    ">",
    ">=",
    "<",
    "<=",
    "contains",
}


def inspect_line(line: str) -> dict[str, Any]:
    """Return basic ScriptB syntax information."""

    stripped = line.strip()

    if not stripped:
        return {"type": "empty"}

    if stripped.startswith("#"):
        return {"type": "comment"}

    first = stripped.split()[0].lower()

    if first in COMMANDS:
        return {
            "type": "command",
            "command": first,
            "valid": True,
        }

    return {
        "type": "unknown",
        "command": first,
        "valid": False,
    }


def inspect_program(source: str) -> list[dict[str, Any]]:
    """Inspect a complete ScriptB source file."""

    results: list[dict[str, Any]] = []

    for number, line in enumerate(
        source.splitlines(),
        start=1
    ):
        result = inspect_line(line)
        result["line"] = number
        results.append(result)

    return results


def get_commands() -> list[str]:
    """Return all supported ScriptB commands."""

    return sorted(COMMANDS)
