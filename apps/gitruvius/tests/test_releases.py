import re
import shutil

from test_gitruvius import Parity


def rows(text):
    found = [dict(re.findall(r'(\w+)=("[^"]*"|\S*)', line)) for line in text.splitlines()]
    return [{key: value.strip('"') for key, value in row.items()} for row in found]


class Commands(Parity):
    def setUp(self):
        super().setUp()
        self.git("rm", "-qr", ".")

    def answer(self, *args, code=0, error=""):
        result = self.ours(*args)
        self.assertEqual((result.returncode, result.stderr), (code, error), result.stdout)
        return rows(result.stdout)


class Versions(Commands):
    def test_discover(self):
        none = [{"result": "none", "hint": "no repo release machinery found; fall back to 'locations'"}]
        self.assertEqual(self.answer("version", "discover", code=1), none)
        for name, text in {
            "src/release.py": "", "scripts/build.sh": "", "mise-tasks/lint": "", ".claude/skills/release/notes.md": "",
            "mise.toml": "[tools]\n[tasks.test]\n[env]\n", "package.json": '{"scripts": ["release"]}',
            "Makefile": "RELEASE := 1\nrelease-notes = x\n\trelease: x\nall:\n", "justfile": "version := '1'\nrelease arg='x':\ntag\n",
        }.items():
            self.write(name, text)
        self.assertEqual(self.answer("version", "discover", code=1), none)
        self.write("package.json", "{not json")
        self.assertEqual(self.answer("version", "discover", code=1), none)
        for name, text in {
            ".claude/skills/release/SKILL.md": "", "mise-tasks/release": "", "scripts/bump.sh": "", "bin/publish": "", "tools/Tag": "",
            "mise.toml": '[tasks.release]\n[tasks."bump:minor"]\n[tasks.release.env]\n[tasks."release]\n', ".config/mise.toml": "[tasks.tag]\n",
            "package.json": '{"scripts": {"test": "x", "bump:minor": "y", "release": "z"}}',
            "Makefile": "release: build\nrelease.all::\n", ".justfile": "release version:\nbump:\n", "cliff.toml": "", "release.toml": "",
        }.items():
            self.write(name, text)
        found = self.answer("version", "discover")
        self.assertEqual([(row.get("kind"), row.get("name")) for row in found], [
            ("project-skill", "release"), ("mise-task", "release"), ("mise-task", "release"), ("mise-task", "bump:minor"), ("mise-task", "tag"),
            ("npm-script", "bump:minor"), ("npm-script", "release"), ("make-target", "release"), ("make-target", "release.all"),
            ("just-recipe", "release"), ("just-recipe", "bump"), ("script", "bump.sh"), ("script", "publish"), ("script", "Tag"),
            ("tool-config", "cargo-release"), ("tool-config", "git-cliff (changelog)"), (None, None),
        ])
        self.assertEqual(found[1], {"kind": "mise-task", "name": "release", "path": "mise-tasks/release", "hint": "mise run release"})
        self.assertEqual(found[13], {"kind": "script", "name": "Tag", "path": "tools/Tag", "hint": "./tools/Tag"})
        self.assertEqual(found[-1], {"result": "found", "count": "16"})

    def test_locations_and_verify(self):
        self.assertEqual(self.answer("version", "locations", "1.2.3", code=1), [{"result": "none", "version": "1.2.3"}])
        self.write("sub/Cargo.lock", "1.2.3\n1.2.3\n")
        self.write("docs/CHANGELOG.md", "1.2.3\n")
        self.commit("generated")
        self.assertEqual(self.answer("version", "verify", "1.2.3"), [{"result": "clean", "version": "1.2.3"}])
        self.write("a:b.json", '  "Version": "1.2.3",\r\n')
        self.write("long.txt", "x\n" + "é" * 90 + "1.2.3\n")
        self.write("blob", b"\0 1.2.3\n")
        self.write("other", "1x2x3\n")
        self.commit("files")
        self.assertEqual(self.answer("version", "locations", "1.2.3"), [
            {"kind": "edit", "path": "Binary file blob matches", "hits": "1"}, {"kind": "edit", "path": "a:b.json", "hits": "1"},
            {"kind": "changelog", "path": "docs/CHANGELOG.md", "hits": "1", "hint": "handled as the changelog, not a bump"},
            {"kind": "edit", "path": "long.txt", "hits": "1"},
            {"kind": "regenerate", "path": "sub/Cargo.lock", "hits": "2", "hint": "cargo update -w"}, {"result": "found", "files": "5"},
        ])
        result = self.ours("version", "verify", "1.2.3")
        self.assertEqual(result.returncode, 1)
        self.assertIn('stale=a:b.json line="1:  "Version": "1.2.3","\n', result.stdout)
        self.assertIn(f"stale=long.txt line=2:{'é' * 78}\n", result.stdout)
        self.assertTrue(result.stdout.endswith("result=STALE files=3\n"))
        for name in ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock", "uv.lock", "Gemfile.lock", "composer.lock",
                     "CHANGELOG.rst", "CHANGES.md", "NEWS.md", "HISTORY.md"):
            self.write(name, "4.5.6")
        self.commit("lock files")
        self.assertEqual({row.get("kind") for row in self.answer("version", "locations", "4.5.6")}, {"regenerate", "changelog", None})
        self.answer("version", "verify", "4.5.6")
        self.answer("version", "verify", "--", "-O=x")
        for args in (["locations"], ["verify", "1", "2"], ["discover", "1"]):
            self.assertEqual(self.ours("version", *args).returncode, 2)
        shutil.rmtree(self.repo / ".git")
        self.assertIn("git grep failed: fatal", self.ours("version", "verify", "1.2.3").stderr)
