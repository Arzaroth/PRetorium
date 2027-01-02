from dataclasses import InitVar, dataclass

from .engine import Retry as Retry
from .engine import Stop as Stop
from .engine import digest, invoke


def sha(value):
    return invoke("sha", head=value)


def require(condition, reason):
    if not condition:
        raise Stop(reason)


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
    allowed_owners: InitVar[list[str]]
    live: bool = False
    method: str = "merge"
    verified_run: int = 0

    def __post_init__(self, allowed_owners):
        invoke("policy", policy=vars(self), allowed_owners=allowed_owners)

    @property
    def lane(self):
        return f"{self.repo}@{self.branch}"

    @property
    def fingerprint(self):
        return digest(["blood-v1", self.legacy_fingerprint])

    @property
    def legacy_fingerprint(self):
        return digest(
            {k: v for k, v in vars(self).items() if k not in ("verified_run", "live")}
        )
