import hashlib
import json
import re
from dataclasses import dataclass


class Stop(Exception):
    pass


class Retry(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise Stop(reason)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def sha(value):
    require(
        isinstance(value, str) and re.fullmatch("[0-9a-f]{40}", value),
        "Expected full commit SHA",
    )
    return value


@dataclass(frozen=True)
class Policy:
    repo: str
    branch: str
    repository_id: int
    installation: int
    workflow_blob: str
    operators: list[str]
    checks: dict[str, int]
    statuses: dict[str, str]
    approvals: int
    ocr: str
    coderabbit: bool
    live: bool = False
    method: str = "merge"
    verified_run: int = 0

    def __post_init__(self):
        require(
            re.fullmatch(r"Arzaroth/[A-Za-z0-9._-]+", self.repo)
            and self.repo.split("/")[1] not in {".", ".."},
            "Owner or repository outside rollout",
        )
        require(
            re.fullmatch("[a-zA-Z0-9_][a-zA-Z0-9_./-]*", self.branch)
            and ".." not in self.branch,
            "Invalid target",
        )
        sha(self.workflow_blob)
        require(
            isinstance(self.operators, list)
            and self.operators
            and all(isinstance(s, str) and s for s in self.operators),
            "Missing operators",
        )
        require(
            self.checks
            and all(
                type(n) is int and n > 0
                for n in [self.repository_id, self.installation, *self.checks.values()]
            ),
            "Pin repository, installation and check App IDs",
        )
        require(
            all(self.statuses.values())
            and type(self.approvals) is int
            and self.approvals >= 0,
            "Invalid gates",
        )
        require(
            self.method in ("merge", "squash")
            and self.ocr in ("local", "hosted")
            and type(self.coderabbit) is bool,
            "Invalid review or merge policy",
        )
        if self.ocr == "hosted":
            require(
                {"OCR / review", "OCR / baseline"} <= self.statuses.keys(),
                "Pin both hosted OCR checks",
            )
        require(
            type(self.live) is bool
            and type(self.verified_run) is int
            and self.live == (self.verified_run > 0),
            "Live policy requires a verified dry run",
        )

    @property
    def lane(self):
        return f"{self.repo}@{self.branch}"

    @property
    def fingerprint(self):
        return digest(
            {k: v for k, v in vars(self).items() if k not in ("verified_run", "live")}
        )
