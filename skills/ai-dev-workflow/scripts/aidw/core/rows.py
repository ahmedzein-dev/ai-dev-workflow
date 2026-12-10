"""Acceptance rows by what their evidence rests on (F2.5.3, FR-4, FR-5). Pure text functions.

The classification is a convention, mechanical and conservative: it never claims that a check covers a criterion.
A segment (the evidence cell split on semicolons) is check-backed only when it begins with a syntactically valid
`check:<id>` reference and holds no judgment marker and no malformed `check:` token; every other segment, including
anything the rule cannot place, is judgment."""
from __future__ import annotations

import re
from typing import List, Optional, Sequence, Tuple

CHECK_KIND = "check-backed"
JUDGMENT_KIND = "judgment-based"
MIXED_KIND = "mixed"
JUDGMENT_MARKERS = ("inspect", "inspection", "inspected", "review", "reviewed", "manual", "manually", "owner",
                    "approved", "confirmed", "judged", "observed")
_MARKER = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(JUDGMENT_MARKERS) + r")(?![A-Za-z0-9])", re.I)
_LEADING_REF = re.compile(r"^check:[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?(?=$|[\s,)])")
_ANY_REF_TOKEN = re.compile(r"(?<![\w:-])check:")
_VALID_REF = re.compile(r"(?<![\w:-])check:[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?(?=$|[\s,)])")
_TOKEN = re.compile(r"(?<![\w-])confirmed-at:([0-9a-f]{10})(?![0-9a-fA-F])")
TOKEN_LENGTH = 10


def segments(evidence: str) -> List[str]:
    return [part.strip() for part in evidence.split(";") if part.strip()]


def segment_is_check_backed(segment: str) -> bool:
    match = _LEADING_REF.match(segment)
    if not match:
        return False
    rest = segment[match.end():]
    if _MARKER.search(rest) or _MARKER.search(segment[:match.end()]):
        return False
    return len(_ANY_REF_TOKEN.findall(segment)) == len(_VALID_REF.findall(segment))


def classify(evidence: str) -> str:
    parts = segments(evidence)
    backed = [segment_is_check_backed(p) for p in parts]
    if parts and all(backed):
        return CHECK_KIND
    if not any(backed):
        return JUDGMENT_KIND
    return MIXED_KIND


def token_for(fingerprint: str) -> str:
    """The canonical reconfirmation token: the first ten lowercase hexadecimal characters of the fingerprint."""
    return f"confirmed-at:{fingerprint[:TOKEN_LENGTH].lower()}"


def tokens_in(evidence: str) -> List[str]:
    return _TOKEN.findall(evidence)


def has_token(evidence: str, fingerprint: str) -> bool:
    return fingerprint[:TOKEN_LENGTH].lower() in tokens_in(evidence) and bool(re.fullmatch(r"[0-9a-f]{64}", fingerprint))


def needs_reconfirmation(rows: dict, fingerprint: str) -> List[Tuple[str, str]]:
    """(row id, kind) for every Passed judgment-based or mixed row without the current token."""
    return [(item, classify(row["evidence"])) for item, row in rows.items()
            if row["status"] == "Passed" and classify(row["evidence"]) != CHECK_KIND
            and not has_token(row["evidence"], fingerprint)]


def downgrade_rows(lines: Sequence[str], table: dict, note: str) -> Tuple[List[str], List[str]]:
    """Rewrite the matrix lines: Passed judgment-based and mixed rows become Not Verified, their text kept and the note
    appended. Never writes Passed. Returns (new lines, changed row ids)."""
    out = list(lines)
    changed: List[str] = []
    header = [h.strip().lower() for h in table["header"]]
    status_col, evidence_col = header.index("status"), header.index("evidence")
    for index, cells in table["rows"]:
        if len(cells) <= max(status_col, evidence_col):
            continue
        item = cells[0].strip().strip("*")
        if cells[status_col].strip().lower() != "passed" or classify(cells[evidence_col]) == CHECK_KIND:
            continue
        new = [c.strip() for c in cells]
        new[status_col] = "Not Verified"
        new[evidence_col] = cells[evidence_col].strip() if note in cells[evidence_col] else f"{cells[evidence_col].strip()} {note}"
        out[index] = "| " + " | ".join(new) + " |"
        changed.append(item)
    return out, changed
