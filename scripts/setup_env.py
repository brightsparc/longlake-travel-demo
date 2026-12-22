"""Bring .env up to date with .env.example, and generate the local tokens it lacks.

Values already in .env are never changed.
"""

import re
import secrets
from pathlib import Path

GENERATED = (
    "AGENT_SERVICE_TOKEN",
    "CONSOLE_API_KEY",
    "ADMIN_TOKEN",
    "QUOTE_SIGNING_KEY",
    "CONSOLE_SESSION_SECRET",
)
_ASSIGNMENT = re.compile(r"^([A-Z][A-Z0-9_]*)=(.*)$", re.MULTILINE)


def update_env(env: Path, example: Path) -> list[str]:
    """Write `env` and return the names of the variables added or generated."""
    text = env.read_text() if env.exists() else ""
    if text and not text.endswith("\n"):
        text += "\n"
    present = {match[1] for match in _ASSIGNMENT.finditer(text)}
    changed = []

    for match in _ASSIGNMENT.finditer(example.read_text()):
        if match[1] not in present:
            text += f"{match[0]}\n"
            changed.append(match[1])

    for name in GENERATED:
        text, count = re.subn(
            rf"^{name}=[ \t]*$", f"{name}={secrets.token_hex(32)}", text, flags=re.MULTILINE
        )
        if count and name not in changed:
            changed.append(name)

    if changed:
        env.touch(mode=0o600)
        env.write_text(text)
    return changed


if __name__ == "__main__":
    names = update_env(Path(".env"), Path(".env.example"))
    print(f"Updated .env: {', '.join(names)}" if names else ".env is up to date")
