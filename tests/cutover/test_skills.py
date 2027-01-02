import tempfile
import unittest
from pathlib import Path

import skills

USAGE = """#!/bin/sh
echo 'Usage: gitruvius COMMAND
  status [--base REF]
  docs scope | impacted [--since REF | --full]
  forge squash set --repo REPOSITORY --value never | always
  pr comment NUMBER (TEXT | - | --body-file FILE) --repo REPOSITORY' >&2
exit 2
"""


class Skills(unittest.TestCase):
    def check(self, page):
        with tempfile.TemporaryDirectory() as temp:
            program, folder = Path(temp, "gitruvius"), Path(temp, "skills")
            program.write_text(USAGE)
            program.chmod(0o755)
            folder.mkdir()
            (folder / "SKILL.md").write_text(page)
            return skills.problems(program, folder)

    def test_known_commands_pass(self):
        page = "Use `gitruvius status`.\n```sh\ngitruvius docs impacted --full   # all --of them\ncat x | gitruvius pr comment <pr> - --repo <slug> --as ci\ngitruvius forge squash set --value always\n```\n"
        self.assertEqual(self.check(page), ([], 4))

    def test_what_gitruvius_lacks_is_named(self):
        page = "`gitruvius pr close 1`, `gitruvius status --head x` and `gitruvius forge always`, or prctl.py."
        found, _ = self.check(page)
        self.assertEqual(found, ["SKILL.md names prctl.py", "SKILL.md: no such command: gitruvius pr close 1", "SKILL.md: status has no --head", "SKILL.md: no such command: gitruvius forge always"])

    def test_spacing_hides_no_option(self):
        found, seen = self.check("```sh\n  gitruvius status  --bogus\n  gitruvius  pr close\n```\n")
        self.assertEqual((found, seen), (["SKILL.md: status has no --bogus", "SKILL.md: no such command: gitruvius pr close"], 2))

    def test_a_folder_without_commands_is_no_success(self):
        self.assertEqual(self.check("Nothing."), (["The skills ask for no command"], 0))


if __name__ == "__main__":
    unittest.main()
