import json
import os
import re
from pathlib import Path

from test_gitruvius import Parity

CASES = json.loads((Path(__file__).parent / "markdown.json").read_text())
PAGE = "brain/features/page.md"

# The frozen parser approximates Markdown. These follow the CommonMark specification instead.
CORRECTED = {
    "- text <!--\n===\n[doc](missing.md) -->": [],
    "[outer ![alt [inner](inner.md)](icon.png)](outer.md)": ["1 missing brain/inner.md", "1 missing brain/icon.png"],
    "<!foo\n[real](ok.md)": [],
}


class Handbook(Parity):
    def setUp(self):
        super().setUp()
        self.map({"brain/BRAIN.md": ["AGENTS.md"]})
        self.write("AGENTS.md", "")
        self.index("[records](decisions/README.md) [one](decisions/DEC-0101-sample.md)")
        self.base = self.commit("handbook")

    def map(self, content):
        return self.write("brain/impact.json", content if isinstance(content, str) else json.dumps(content))

    def index(self, text):
        self.write("brain/BRAIN.md", "[records](decisions/README.md) [one](decisions/DEC-0101-sample.md)\n" + text)

    def brain(self, *args, **options):
        return self.same("brain", "check", *args, **options)

    def page(self, text, **options):
        self.index("[page](features/page.md)")
        self.write(PAGE, text)
        return self.brain(**options)


class Links(Handbook):
    def test_markdown_cases(self):
        self.index("\n".join(f"[x]({number:03}.md)" for number in range(len(CASES))))
        for number, text in enumerate(CASES):
            self.write(f"brain/{number:03}.md", text)
        answers = []
        for result in (self.theirs("brain", "check"), self.ours("brain", "check")):
            self.assertEqual(result.returncode, 1)
            found = [[] for _ in CASES]
            for line in result.stderr.splitlines():
                number, problem = re.fullmatch(r"brain/(\d{3})\.md:(.*)", line).groups()
                found[int(number)].append(problem)
            answers.append(found)
        self.assertEqual(len(CASES), 256)
        for text, frozen, built in zip(CASES, *answers):
            with self.subTest(text=text):
                self.assertEqual(built, CORRECTED.get(text, frozen))
                self.assertEqual(built != frozen, text in CORRECTED)

    def test_tables_and_long_titles(self):
        self.index("` ``src/a.ts`` [x](a.md) \\` `` ` `` `b`\n[y](b.md) ` `` c")
        self.brain(says="brain/BRAIN.md:3 missing brain/b.md")
        self.index('| a | b |\n|---|---|\n| [x](a.md) | `c` [y](b.md) |\n| z | [w](c.md) |\n\n'
                   'text `a\nb` [x](d.md\n"t\nu") and\n[y](e.md) ``` ` ``` [z][r\ns] [w](f.md)\n\n[r s]: g.md\n')
        self.brain(says="brain/BRAIN.md:12 missing brain/f.md")

    def test_destinations(self):
        self.write("build/guide book.md", "")
        self.write("brain/manifest.json", "{}")
        (self.repo / "alias").symlink_to("build")
        (self.repo / "brain/topic.md").symlink_to("../build/guide book.md")
        (self.repo / "outside").symlink_to("..")
        (self.repo / "rooted").symlink_to(self.repo / "build")
        (self.repo / "loop").symlink_to("loop")
        os.symlink("AGENTS.md/", self.repo / "slash")
        for target, says in (
            ("/build/guide%20book.md#x", ""), ("../alias/guide%20book.md", ""), ("topic.md", ""), ("//example.org/x", ""),
            ("mailto:a@b.c", ""), ("#here", ""), ("?q", ""), ("../build/", ""), ("../build/.", ""), ("..", ""), ("a+b:c", ""),
            ("https://[bad", "invalid URL"), ("../../private", "invalid local target"), ("/../private", "invalid local target"),
            ("../outside/repo/AGENTS.md", "invalid local alias"), ("../outside/x", "invalid local target"),
            ("../rooted/guide%20book.md", "invalid local alias rooted"), ("../loop", "invalid local target"),
            ("gone/../../AGENTS.md", "invalid local target"), ("../AGENTS.md/x", "invalid local target"),
            ("///missing.md", "missing missing.md"), ("///AGENTS.md", ""),
            ("manifest.json/", "not a directory"), ("manifest.json/.", "not a directory"), ("gone.md", "missing brain/gone.md"),
            ("1a:b", "missing brain/1a:b"), ("a%ffb", "missing"),
        ):
            with self.subTest(target=target):
                self.index(f"[topic](topic.md) [x]({target})")
                self.brain(ok=not says, says=says)
        for target in ("../slash", "../AGENTS.md/../AGENTS.md"):
            with self.subTest("The helper accepts these before Python 3.13", target=target):
                self.index(f"[topic](topic.md) [x]({target})")
                self.assertEqual(self.ours("brain", "check").stderr, f"brain/BRAIN.md:2 invalid local target brain/{target}\n")

    def test_ignored_files_are_not_part_of_the_checkout(self):
        self.write(".gitignore", "build/\nbrain/local.md\n")
        (self.repo / "build/sub").mkdir(parents=True)
        (self.repo / "build/guide.md").symlink_to("../AGENTS.md")
        (self.repo / "alias").symlink_to("brain")
        (self.repo / "brain/local.md").symlink_to("../AGENTS.md")
        for target, says in (("/build/guide.md", "invalid local alias build/guide.md"), ("/alias/impact.json", ""),
                             ("/alias/local.md", "invalid local alias brain/local.md"), ("/build/sub/../../AGENTS.md", "alias build/sub")):
            with self.subTest(target=target):
                self.index(f"[a]({target})")
                self.brain(ok=not says, says=says)
        self.git("add", "-f", "build/guide.md")
        self.index("[a](/build/guide.md)")
        self.brain(ok=True)


class Pages(Handbook):
    def test_documents_stay_inside_the_checkout(self):
        secret = self.root / "outside"
        secret.write_text("[example](private-target)")
        page = self.repo / "brain/a.md"
        self.index("[a](a.md)")
        for path in ("brain/a.md", "brain/impact.json"):
            with self.subTest(path=path):
                page.touch()
                (self.repo / path).unlink()
                (self.repo / path).symlink_to(secret)
                self.assertNotIn("private-target", self.brain(says=f"{path}: outside the checkout").stderr)
                (self.repo / path).unlink()
                self.map({"brain/BRAIN.md": ["AGENTS.md"]})
        page.unlink()
        page.symlink_to("gone.md")
        self.brain(says="brain/a.md: expected a regular checkout file")
        page.unlink()
        page.write_bytes(b"\xff")
        self.brain(says="brain/a.md: cannot read document", reworded=True)
        page.write_bytes(b"[x](gone.md)\r\n\r[y](b.md)")
        self.brain(says="brain/a.md:3 missing brain/b.md")
        page.unlink()
        (self.repo / "brain/impact.json").unlink()
        self.brain(says="brain/impact.json: cannot read document", reworded=True)
        (self.repo / "brain/impact.json").mkdir()
        self.brain(says="brain/impact.json: expected a regular file")

    def test_every_alias_of_a_document_is_tracked(self):
        self.write(".gitignore", "private/\n")
        self.write("private/text", "")
        self.write("private/map", json.dumps({"brain/BRAIN.md": ["AGENTS.md"]}))
        for path, target in (("brain/impact.json", "../private/map"), ("AGENTS.md", "private/text")):
            (self.repo / path).unlink()
            (self.repo / path).symlink_to(target)
            self.brain(says=f"{path}: unavailable in a clean checkout")
            self.git("add", "-f", "private/" + Path(target).name)
        self.brain(ok=True)

    def test_every_page_is_reachable(self):
        self.write("brain/a.md", "[b](b.md)")
        self.write("brain/b.md", "[a](a.md)")
        self.write("openspec/specs/x/spec.md", "[gone](gone.md)")
        self.brain(says="Unreachable from brain/BRAIN.md: brain/b.md")
        self.index("![image](a.md) [![b](a.md)](AGENTS.md)")
        self.brain(says="Unreachable from brain/BRAIN.md: brain/a.md")
        (self.repo / "brain/c.md").symlink_to("a.md")
        self.index("[c](c.md)")
        self.brain(says="openspec/specs/x/spec.md:1 missing openspec/specs/x/gone.md")
        (self.repo / "openspec/specs/x/spec.md").unlink()
        self.brain(ok=True)
        (self.repo / "AGENTS.md").unlink()
        self.brain(says="Missing AGENTS.md")
        self.write("AGENTS.md", "")
        self.write("brain/BRAIN.md", "[c](c.md) [records](decisions/README.md)")
        self.brain(says="Unreachable from brain/BRAIN.md: brain/decisions/DEC-0101-sample.md")
        self.write("brain/decisions/README.md", "[all](.)")
        self.brain(ok=True)

    def test_sources(self):
        source = "[Guide](../../AGENTS.md)"
        ends, needs = "must end with Sources", "needs a source link"
        for text, says in (
            (f"# F\n\n## Sources\n\n{source}", ""), ("", ends), (f"# F\n{source}", ends), (f"# F\n\n## Sources\n## Notes\n{source}", ends),
            (f"# F\n\n## Sources\n# Notes\n{source}", ends), (f"# F\n\n## Sources\n### Notes\n{source}", ""),
            (f"# F\n\n## Sources\n\nNotes\n---\n\n{source}", ends), (f"# F\n\n## Sources\n\nNotes\n===\n\n{source}", ends),
            (f"# F\n\n## Sources\n\n---\n\n{source}", ""), (f"# F\n\nSources\n---\n{source}", ends),
            (f"# F\n\n  ## Sources ##\n{source}", ""), (f"# F\n\n##\tSources   \n{source}", ""), (f"# F\n\n## sources\n{source}", ends),
            (f"# F\n\n- x\n  ## Sources\n  {source}", ends), (f"# F\n\n> ## Sources\n> {source}", ends),
            (f"# F\n\n## Sources\n\n- {source}\n---", ""), (f"# F\n\n## Sources\n\n- {source}\nmore\n---", ""),
            (f"# F\n\n## Sources\n\n> {source}\n---", ""), ("# F\n\n## Sources\n\n[src]\n\n[src]: ../../AGENTS.md\n---", ""),
            ("# F\n\n[g][c]\n\n## Sources\n\n[c]: ../../AGENTS.md", needs), ("# F\n\n## Sources\n[Brain](../BRAIN.md)", needs),
            ("# F\n\n## Sources\n![x](../../AGENTS.md)", needs), ("# F\n\n## Sources\n[dir](../../brain)", needs),
            ("# F\n\n## Sources\n```\n" + source + "\n```", needs), ("# F\n\n## Sources\n<pre>\n" + source + "\n</pre>", needs),
            (f"# F\n\n<!-- note --> ## Sources\n{source}", ends), (f"# F\n\n## Sources\n## Sources\n{source}", ends),
        ):
            with self.subTest(text=text):
                self.page(text, ok=not says, says=says)
        self.write("brain/features/index.md", "nothing")
        self.index("[index](features/index.md) [page](features/page.md)")
        self.write(PAGE, f"# F\n\n## Sources\n\n{source}")
        self.brain(ok=True)

    def test_planned_pages(self):
        for title, planned in (
            ("# F (Planned)", True), ("# F **(Planned)**", True), ("# F <em>(Planned)</em>", True), ("# F", False),
            ("# F `(Planned)`", False), ("<!-- (Planned) -->\n# F", False), ("# F (Planned)-x", False),
            ('# [F](https://a.org "x (Planned) y")', False), ("# [F](https://a.org)[ (Planned)](https://b.org)", True),
            ("# F [(Planned)](https://a.org)[-only](https://b.org)", False), ("# F ![x (Planned)](https://a.org/b.svg)", False),
            ("# F ![Roadmap [v2] (Planned) x][b]\n\n[b]: https://a.org/b.svg", False), ("# [F (Planned)](../../AGENTS.md)", True),
            ("# F\n\n## Roadmap (Planned)", False), ("#\n# F (Planned)", True), ('# <i title="a (Planned) b">F</i>', False),
            ("# F <https://a.org/> (Planned)", True), ("# One\n# F (Planned)", False),
        ):
            with self.subTest(title=title):
                self.page(f"{title}\n\n## Sources\nPending.", ok=planned, says="" if planned else "needs a source link")
        for body in ("", "[x]: gone.md"):
            self.page(f"# F (Planned)\n\n## Sources\n{body}", says="must end with Sources")


class Impact(Handbook):
    def setUp(self):
        super().setUp()
        self.index("[a](a.md) [b](b.md)")
        self.write("brain/a.md", "")
        self.write("brain/b.md", "")
        self.write("api.rs", "")
        self.map({"brain/a.md": ["api.rs"], "brain/b.md": ["src/*", "ap[h-j].rs"]})
        self.write("src/deep/x.rs", "")
        self.base = self.commit("map")

    def test_the_map_is_valid(self):
        for content, says in (
            ("{", "brain/impact.json: "), ("{}", "needs a contract map"), ("[]", "needs a contract map"), ("1", "needs a contract map"),
            ({"gone.md": ["api.rs"]}, "Invalid impact entry: gone.md"), ({"api.rs": ["api.rs"]}, "Invalid impact entry: api.rs"),
            ({"brain/a.md": None}, "Invalid impact entry"), ({"brain/a.md": []}, "Invalid impact entry"),
            ({"brain/a.md": [None, 1, "", True, False, "gone*"]}, "no files match gone*"), ({"brain/a.md": ["src/deep/*", "[!b]pi.rs", "ap?.rs"]}, ""),
            ({"brain/a.md": ["[]a]pi.rs", "ap[", "[a"]}, "no files match ap["), ({"brain/a.md": ["ap[!i].rs"]}, "no files match"),
        ):
            with self.subTest(content=content):
                self.map(content)
                self.brain(ok=not says, says=says, reworded=content == "{")

    def span(self, base=None, **options):
        return self.brain("--base", base or self.base, **options)

    def test_a_change_updates_its_pages(self):
        self.write("api.rs", "new")
        self.span(says="Commit changes")
        self.brain(ok=True)
        self.commit("change")
        self.span(says="api.rs affects brain/a.md.")
        self.write("brain/a.md", "new")
        self.commit("document", "Brain-unchanged: brain/b.md | \nBrain-unchanged: brain/b.md | \u00a0none")
        self.span(says="api.rs affects brain/b.md.")
        self.commit("explain", "Brain-unchanged: brain/b.md | same format\nBrain-unchanged: brain/c.md | other")
        self.span(ok=True)
        self.write("src/deep/x.rs", "new")
        self.commit("again")
        self.span(says="api.rs affects brain/b.md.")

    def test_a_mode_change_is_no_update(self):
        self.write("api.rs", "new")
        (self.repo / "brain/a.md").chmod(0o755)
        self.write("brain/b.md", "new")
        self.commit("change")
        self.span(says="api.rs affects brain/a.md.")

    def test_an_older_map_still_counts(self):
        self.map({"brain/a.md": ["AGENTS.md"]})
        self.write("api.rs", "new")
        self.commit("drop the mapping")
        self.span(says="api.rs affects brain/b.md.")
        for content, says in (("{", "brain/impact.json: "), ("[]", "Invalid base contract map"), ('{"brain/a.md": 1}', "Invalid base contract: brain/a.md")):
            with self.subTest(content=content):
                self.git("reset", "-q", "--hard", self.base)
                self.map(content)
                base = self.commit("broken")
                self.map({"brain/a.md": ["AGENTS.md"]})
                self.commit("repair")
                self.span(base, says=says, reworded=content == "{")
        self.git("reset", "-q", "--hard", self.base)
        self.git("rm", "-q", "brain/impact.json")
        base = self.commit("none")
        self.map({"brain/a.md": ["AGENTS.md"]})
        self.commit("new")
        self.span(base, ok=True)

    def test_audit_lists_later_changes(self):
        self.brain("--audit", ok=True)
        for number in range(7):
            self.write("api.rs", str(number))
            self.commit(f"change {number}")
        self.write("brain/b.md", "new")
        self.commit("document")
        self.brain("--audit", ok=True, says="Review brain/a.md against changes since")
        self.git("checkout", "-qb", "side")
        self.commit("side")
        self.git("checkout", "-q", "-")
        self.git("merge", "-q", "--no-ff", "--no-commit", "side")
        self.write("src/deep/x.rs", "merge only")
        self.commit("merge")
        self.brain("--audit", ok=True, says="Review brain/b.md")
        self.map({"brain/a.md": ["AGENTS.md"], "brain/new.md": ["AGENTS.md"]})
        self.index("[a](a.md) [b](b.md) [new](new.md)")
        self.write("brain/new.md", "")
        self.brain("--audit", ok=True)
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        self.git("clone", "-q", "--depth", "1", f"file://{self.repo}", str(self.root / "shallow"))
        self.repo = self.root / "shallow"
        self.brain(ok=True)
        self.brain("--audit", says="git fetch --unshallow")
        self.brain("--base", "HEAD", says="git fetch --unshallow")
