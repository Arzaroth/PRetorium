#!/usr/bin/env python3
"""Check that the prepared skills only ask for commands Gitruvius has.

Usage: skills.py GITRUVIUS SKILLS_CHECKOUT"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORD = re.compile(r"[a-z][a-z-]*$")


def offered(program):
    """Each command of the usage text with the options it takes."""
    answer = subprocess.run([program], capture_output=True, text=True)
    commands, general = {}, {"--forge", "--as"}
    for line in (answer.stdout + answer.stderr).split("\n")[1:]:
        if not line.startswith("  "):
            continue
        options, group = set(re.findall(r"--[a-z-]+", line)), line.split()[0]
        for part in re.split(r" \| (?![^(\[]*[)\]])", line.strip()):
            words = part.split()
            words = words if words[0] == group else [group, *words]
            name = [word for word in words[:3] if WORD.match(word)]
            commands[" ".join(name)] = options | (general if group in ("forge", "pr") else set())
            if "--" in part:
                break
    return commands


def asked(text):
    """The commands in code of a page, with their options."""
    spans = re.findall(r"`(gitruvius [^`]+)`", re.sub(r"```.*?```", "", text, flags=re.S))
    for block in re.findall(r"```.*?```", text, re.S):
        spans += re.findall(r"(?:^|\| )(gitruvius .+?)(?:\s{2,}|\s+#|$)", block, re.M)
    return [" ".join(span.split()) for span in spans]


def problems(program, checkout):
    commands, found, seen = offered(program), [], 0
    helpers = {Path(entry["helper"]).name for entry in json.loads((ROOT / "contracts/operations/commands.json").read_text())["commands"]}
    for page in sorted(Path(checkout).rglob("*.md")):
        text, name = page.read_text(), page.relative_to(checkout)
        found += [f"{name} names {helper}" for helper in sorted(helpers) if re.search(rf"\b{re.escape(helper)}\b", text)]
        for command in asked(text):
            words = command.split()[1:]
            known = next((" ".join(words[:size]) for size in (3, 2, 1) if " ".join(words[:size]) in commands), None)
            seen += 1
            if known is None:
                found.append(f"{name}: no such command: {command}")
            elif unknown := set(re.findall(r"(?<![\w-])--[a-z-]+", command)) - commands[known]:
                found.append(f"{name}: {known} has no {', '.join(sorted(unknown))}")
    left = [str(path.relative_to(checkout)) for path in Path(checkout).rglob("*.py") if path.name in helpers]
    return found + [f"{path} is still there" for path in sorted(left)] + ([] if seen else ["The skills ask for no command"]), seen


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    found, seen = problems(*sys.argv[1:])
    print("\n".join(found) or f"{seen} commands checked")
    raise SystemExit(bool(found))
