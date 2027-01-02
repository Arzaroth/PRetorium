import json
import unittest

from rehearse import HERE, ROOT, assign

COMPONENT = {
    "source": "demo",
    "layers": [{"name": "service", "paths": ["src/", ".repo/test"]}],
    "left": {".repo/": "copy"},
}


class Assignment(unittest.TestCase):
    def test_the_most_specific_rule_wins(self):
        paths = ["src/main.blood", ".repo/test", ".repo/scan"]
        self.assertEqual(
            assign(COMPONENT, paths),
            {"src/main.blood": "service", ".repo/test": "service", ".repo/scan": None},
        )

    def test_every_file_needs_a_destination_or_a_reason(self):
        paths = ["src/main.blood", ".repo/test", ".repo/scan"]
        with self.assertRaisesRegex(SystemExit, "src.txt"):
            assign(COMPONENT, [*paths, "src.txt"])
        with self.assertRaisesRegex(SystemExit, ".repo/test"):
            assign(COMPONENT, ["src/main.blood", ".repo/scan"])

    def test_manifest_uses_the_frozen_sources(self):
        pins = json.loads((ROOT / "contracts/review/sources.json").read_text())
        components = json.loads((HERE / "imports.json").read_text())
        self.assertEqual(len({c["into"] for c in components}), len(components))
        for component in components:
            self.assertTrue(pins[component["source"]]["url"].endswith(component["repository"]))
            self.assertTrue(all(component["left"].values()))
            self.assertTrue(all(layer["verify"] for layer in component["layers"]))


if __name__ == "__main__":
    unittest.main()
