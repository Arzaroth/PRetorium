import re

from test_gitruvius import Parity


class Docs(Parity):
    """The commands that help an agent find the documents a change touches."""

    def docs(self, name, *args, ok=True, **expected):
        result = self.ours("docs", name, *args)
        self.assertEqual((result.returncode, result.stderr), (0 if ok else 1, ""))
        rows = [dict(re.findall(r'(\w+)=("[^"]*"|\S*)', line)) for line in result.stdout.splitlines()]
        return [{key: value.strip('"') for key, value in row.items()} for row in rows]

    def setUp(self):
        super().setUp()
        self.git("rm", "-qr", ".")
        self.write("apps/web/server/api/x.ts", "x\n")
        self.write("apps/web/package.json", "{}\n")
        self.write("brain/dms.md", "Lives in `apps/web/server/api/x.ts`.\n")
        self.write("brain/client.md", "The app is under `apps/web/`.\n")
        self.write("dist/out.js", "")
        self.base = self.commit("first")

    def test_a_first_commit_changes_everything(self):
        self.git("checkout", "-q", "--orphan", "first")
        first = self.commit("first")
        rows = self.docs("scope")
        self.assertEqual(rows[0]["scope"], f"last commit ({first[:9]})")
        self.assertEqual((rows[0]["changed"], rows[0]["code"]), ("4", "2"))
        self.assertEqual(self.docs("impacted")[-1]["result"], "found")
        self.write("staged.py", "")
        self.git("add", "-A")
        self.assertEqual(self.docs("scope"), rows)
        self.commit("second")
        self.git("clone", "-q", "--depth", "1", f"file://{self.repo}", str(self.root / "shallow"))
        self.repo = self.root / "shallow"
        self.assertIn("git fetch --unshallow", self.ours("docs", "scope").stderr)

    def test_scope(self):
        self.write("b c.py", "y")
        self.write("brain/dms.md", "new\n")
        last = self.commit("second")
        rows = self.docs("scope")
        self.assertEqual(rows[0], {"scope": f"last commit ({last[:9]})", "range": f"{last}~1..{last}", "changed": "2", "code": "1", "docs": "1"})
        self.assertEqual(rows[1:], [{"kind": "code", "path": "b c.py"}, {"kind": "doc-already-touched", "path": "brain/dms.md"}])
        self.assertEqual(self.docs("scope", "--since", self.base)[0]["scope"], f"since {self.base}")
        self.assertEqual(self.docs("scope", "--full")[0], {"scope": "full", "range": "(all tracked)", "changed": "5", "code": "3", "docs": "2"})
        self.git("checkout", "-qb", "side", self.base)
        self.write("side.py", "")
        self.commit("side")
        self.git("checkout", "-q", "-")
        self.git("merge", "-q", "--no-ff", "side")
        merge = self.git("rev-parse", "HEAD")
        rows = self.docs("scope")
        self.assertEqual((rows[0]["scope"], rows[1]["path"]), (f"last merged branch ({merge[:9]})", "side.py"))
        self.assertEqual(self.docs("scope", "--since", "missing", ok=False)[0]["changed"], "0")

    def test_an_empty_repository(self):
        self.git("update-ref", "-d", "HEAD")
        self.git("rm", "-qr", "--cached", ".")
        self.assertEqual(self.docs("scope", ok=False)[0]["scope"], "empty repo")
        self.assertEqual(self.docs("links"), [{"result": "clean", "count": "0"}])

    def test_markers(self):
        self.assertEqual(self.docs("markers", ok=False)[-1]["result"], "none")
        for number, text in enumerate(("Last updated: 2026-01-15", "<!-- last-updated: abc1234 -->", "LAST REVIEWED = v1.2.3", "as of '2026-02-01")):
            self.write(f"d{number}.md", "é" * 100 + "\n" + text)
        self.write("late.md", "x" * 4000 + "as of 2026-02-01")
        (self.repo / "link.md").symlink_to("gone.md")
        self.commit("markers")
        rows = self.docs("markers")
        self.assertEqual([row.get("marker") for row in rows], ["2026-01-15", "abc1234", "v1.2.3", "2026-02-01", None])
        self.assertEqual(rows[-1]["docs"], "4")

    def test_impacted(self):
        self.write("apps/web/server/api/x.ts", "new\n")
        (self.repo / "link.md").symlink_to("gone.md")
        self.commit("change")
        rows = self.docs("impacted")
        self.assertEqual(rows[1:], [{"doc": "brain/dms.md", "cites": "1", "files": "apps/web/server/api/x.ts"}, {"result": "found"}])
        self.write("apps/web/package.json", "{1}\n")
        self.commit("parent")
        self.assertEqual(self.docs("impacted", ok=False)[-1]["result"], "none")
        names = [f"src/{number}.py" for number in range(8)]
        for name in names:
            self.write(name, "")
        self.write("brain/dms.md", " ".join(reversed(names)))
        self.commit("many")
        self.assertEqual(self.docs("impacted", "--full")[1], {"doc": "brain/dms.md", "cites": "8", "files": ",".join(names[:6])})
        self.write("brain/dms.md", "only text")
        self.commit("text")
        self.assertEqual(self.docs("impacted", ok=False)[0]["result"], "no_code_changes")

    def test_links(self):
        self.write(".gitignore", ".output/\n")
        self.write("brain/dms.md", "\n".join((
            "See [b](./b.md), [c](../apps) and [d](/apps/web). [e](https://e.com) [f](#x) [g](mailto:a@b.c)",
            "`server/api/x.ts` `./dms.md/x.ts` `src/gone.ts` [late](gone.md#x)",
            "`app/use{A,B}.ts` `app/use<F>.ts` `a/_n/*.js` `drizzle/NNNN_name.sql` `.output/public/build.json`",
            "`and/or` `a b/c.ts` `/abs/x.ts` `~/x.ts` `http://x/y.js` `a/b/c/d/e/f/g/h/i/j.ts` `$HOME/x.ts` `gone.ts`",
            "```", "[code](gone.md) `src/gone.ts`", "```",
        )))
        for name in ("CHANGELOG.md", "TODO.md", "i18n/changelogs/fr.md"):
            self.write(name, "Added `src/never.ts`.\n")
        (self.repo / "link.md").symlink_to("gone.md")
        self.commit("links")
        self.assertEqual(self.docs("links", ok=False), [
            {"kind": "link", "doc": "brain/dms.md", "line": "1", "target": "b.md"},
            {"kind": "link", "doc": "brain/dms.md", "line": "2", "target": "gone.md"},
            {"kind": "source", "doc": "brain/dms.md", "line": "2", "target": "dms.md/x.ts"},
            {"kind": "source", "doc": "brain/dms.md", "line": "2", "target": "src/gone.ts"},
            {"result": "broken", "count": "4"},
        ])
        self.assertEqual(self.docs("links", "--docs", "brain/client.md"), [{"result": "clean", "count": "0"}])

    def test_ignored_targets_are_judged_by_their_path(self):
        self.write(".gitignore", "/gone.md\n/brain/made.md\n")
        self.write("brain/dms.md", "[x](gone.md) [y](../gone.md) [z](made.md) [out](../../../gone.md) `brain/made.md/x.ts`")
        self.commit("ignored")
        rows = self.docs("links", ok=False)
        self.assertEqual([row.get("target") for row in rows], ["gone.md", "../../../gone.md", None])

    def test_documents_stay_inside_the_checkout(self):
        (self.root / "private.md").write_text("as of 2026-02-01 apps/web/server/api/x.ts [x](secret.md)")
        (self.repo / "link.md").symlink_to("../private.md")
        self.commit("link")
        self.docs("markers", ok=False)
        self.assertEqual(len(self.docs("impacted", "--full")), 3)
        self.docs("links")
        for path in ("link.md", "../private.md", "gone.md"):
            result = self.ours("docs", "links", "--docs", path)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (1, "", f"Cannot read {path} in this checkout\n"))

    def test_options_cannot_reach_git(self):
        for option in (["--since=--output=../report"], ["--since", "--output=../report"], ["--since"], ["--since", "HEAD", "--full"],
                       ["--full", "--since=HEAD"]):
            self.assertEqual(self.ours("docs", "scope", *option).returncode, 2, option)
        for command in (["review", "limits"], ["decisions", "check"], ["brain", "check"]):
            self.assertEqual(self.ours(*command, "--base=--output=../report").returncode, 2, command)
        self.assertFalse((self.root / "report").exists())
