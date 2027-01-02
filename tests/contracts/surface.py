"""Print the command line of one frozen helper without running it."""

import argparse
import json
import runpy
import sys
from pathlib import Path


class Found(Exception):
    pass


def options(parser):
    rows = []
    for action in parser._actions:
        if isinstance(action, (argparse._HelpAction, argparse._SubParsersAction)):
            continue
        row = {"name": action.option_strings[0] if action.option_strings else action.dest}
        if action.required:
            row["required"] = True
        if action.choices:
            row["choices"] = list(action.choices)
        default = action.default
        if default is not None and default is not False and default != argparse.SUPPRESS:
            row["default"] = default
        if action.nargs == 0 or isinstance(action, argparse.BooleanOptionalAction):
            row["flag"] = True
        rows.append(row)
    return rows


def capture(parser, *_args, **_kw):
    found = {"options": options(parser)}
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            found["commands"] = {
                name: options(child) for name, child in action.choices.items()
            }
    raise Found(found)


script = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(script.parent))
sys.argv = [str(script)]
argparse.ArgumentParser.parse_args = capture
try:
    runpy.run_path(str(script), run_name="__main__")
except Found as found:
    print(json.dumps(found.args[0]))
