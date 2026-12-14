"""Additional feature-mode evidence inside the existing approved documents."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional

from aidw.infra.text import read_text
from aidw.records.markdown import Doc
from aidw.store.config import task_dir

# Fields live inside the existing hash-bound documents. Conditional entries
# require either applicable analysis or an explicit, reasoned N/A disposition.
RULES = (
    ("L1", "spec", "Affected requirements", False),
    ("L1", "spec", "Impact notes", False),
    ("L1", "spec", "Relevant questions", True),
    ("L2", "spec", "Applicable NFRs", True),
    ("L2", "plan", "Consequential decisions", True),
    ("L2", "spec", "Failure cases", False),
    ("L2", "plan", "Diagrams", True),
    ("L3", "plan", "Design analysis", False),
    ("L3", "plan", "Capacity analysis", True),
    ("L3", "plan", "Failure analysis", False),
    ("L3", "plan", "Security review", False),
    ("L3", "plan", "Validation strategy", False),
)


def _substantive(value: str) -> bool:
    cleaned = value.lstrip("([<{*`_ ").strip()
    return (len(re.findall(r"[^\W_]+", cleaned)) >= 2
            and not re.match(r"(?i)^(?:none|tbd|todo|n[./ ]?a\.?|pending|unavailable|not applicable)\b", cleaned)
            and not value.startswith(("[", "<", "`")))


def problems(repo: Path, state: dict[str, Any], document: str, *, content: Optional[str] = None) -> list[str]:
    level = state.get("depth", {}).get("resolved")
    if not level or level == "L0":
        return []
    path = task_dir(repo, state["id"]) / f"{document}.md"
    doc = Doc(content if content is not None else read_text(path) if path.is_file() else "")
    result = []
    for minimum, target, label, conditional in RULES:
        if level < minimum or document != target:
            continue
        matches = [value.strip() for _, key, value in doc.labels if key.casefold() == label.casefold()]
        if len(matches) == 1:
            value = matches[0]
            inapplicable = re.fullmatch(r"(?i)not applicable [—-] (.+)", value)
            if inapplicable:
                if conditional and _substantive(inapplicable[1]):
                    continue
            elif _substantive(value):
                continue
        detail = " Record applicability and a reason if inapplicable." if conditional else ""
        result.append(f"Depth {level} requires {label} in {document}.md.{detail}")
    return result
