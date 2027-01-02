"""Run the tests of one folder and write what happened to each.

Usage: runner.py FOLDER list OUTPUT | runner.py FOLDER run OUTPUT CLASS
"""

import json
import sys
import unittest


class Outcomes(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.seen = {}

    def note(self, test, outcome):
        if self.seen.get(test.id()) != "failed":
            self.seen[test.id()] = outcome

    def startTest(self, test):
        super().startTest(test)
        self.note(test, "unfinished")

    def addSuccess(self, test):
        self.note(test, "passed")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.note(test, "skipped")

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err:
            self.note(test, "failed")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.note(test, "failed")

    def addError(self, test, err):
        super().addError(test, err)
        self.note(test, "failed")

    def addUnexpectedSuccess(self, test):
        self.note(test, "failed")


def flat(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flat(item)
        else:
            yield item


def main(folder, action, output, *group):
    sys.path.insert(0, folder)
    tests = list(flat(unittest.defaultTestLoader.discover(folder)))
    if unittest.defaultTestLoader.errors:
        sys.exit("\n".join(unittest.defaultTestLoader.errors))
    if action == "list":
        found = [test.id() for test in tests]
    else:
        result = Outcomes()
        unittest.TestSuite(test for test in tests if test.id().rpartition(".")[0] == group[0]).run(result)
        problems = [text for _, text in result.failures + result.errors]
        found = {"outcomes": result.seen, "problems": problems}
    with open(output, "w") as file:
        json.dump(found, file)


main(*sys.argv[1:])
