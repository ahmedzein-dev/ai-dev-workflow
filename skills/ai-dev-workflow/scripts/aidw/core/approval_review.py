"""Bounded local approval review. Terminal access does not authenticate the operator."""
from __future__ import annotations

import difflib
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from aidw.adapters.safe_manifest import read_manifest
from aidw.errors import WorkflowError
from aidw.infra.secrets import assert_record_privacy
from aidw.infra.text import norm, sha256_text


def read_review_text(repo: Path, path: Path) -> str:
    raw = read_manifest(repo, path.relative_to(repo).as_posix(), 65536, errors="strict", normalize=False)
    if raw is None:
        raise WorkflowError("Review requires a readable regular UTF-8 file of at most 64 KiB.")
    content = raw.replace("\r\n", "\n")
    if any(not c.isprintable() and c not in "\t\n" for c in content):
        raise WorkflowError("Review refused unsafe control characters.")
    if len(content.splitlines()) > 1000:
        raise WorkflowError("Review exceeds the 1000-line limit.")
    assert_record_privacy(raw, "the review content")
    return raw


@dataclass(frozen=True)
class ApprovalReview:
    task: str
    document: str
    version: int
    raw: str
    prior: Optional[str]
    context: str
    delta: Optional[str] = None  # F5.3.2 amendment delta, printed before the diff of a renewal

    @property
    def digest(self) -> str:
        return sha256_text(self.raw)

    @property
    def confirmation(self) -> str:
        challenge = hashlib.sha256((self.context + self.task + self.document + str(self.version) +
                                  hashlib.sha256(self.raw.encode()).hexdigest()).encode()).hexdigest()
        return f"approve {self.task} {self.document} {challenge[:12]}"

    def render(self) -> str:
        header = [f"Review {self.task} / {self.document} v{self.version}",
                  "A1 interactive CLI; operator unverified.",
                  f"SHA-256 (UTF-8, LF): {self.digest}"]
        exact = hashlib.sha256(self.raw.encode()).hexdigest()
        if exact != self.digest:
            header.append(f"Raw file SHA-256: {exact}")
        current = norm(self.raw)
        if self.prior is None:
            header.append("First approval. Full document follows.")
            lines = current.splitlines()
        else:
            if self.delta:
                header.extend(self.delta.splitlines())
            header.append("Changes from the verified prior snapshot:")
            lines = list(difflib.unified_diff(norm(self.prior).splitlines(True), current.splitlines(True),
                                              "prior", "current", lineterm="\n"))
            lines = [line.rstrip("\n") if line.endswith("\n") else line + " [no newline]" for line in lines]
        return "\n".join(header + ["| " + line for line in lines])
