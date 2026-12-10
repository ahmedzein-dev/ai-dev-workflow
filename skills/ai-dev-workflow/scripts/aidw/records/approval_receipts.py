"""Bounded wire shapes for signed approval records and request data."""
from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
import hashlib
import json
import re
import struct
from typing import Any

from aidw.constants import SLUG_RE
from aidw.errors import WorkflowError
from aidw.infra.secrets import assert_no_secrets

NAMESPACE = "aidw-approval-receipt-v1"
MAX_ARMOR = 16 * 1024
MAX_RESPONSE = 64 * 1024
MAX_EVIDENCE = 4096
MAX_DOCUMENT = 65536
MAX_REQUEST = 512 * 1024  # JSON escaping of the bounded review can expand beyond the document size.
MAX_TRUST = 256 * 1024
SIGNED_CHANNELS = ("A2", "A3")
DOCUMENTS = ("spec", "plan")
ED25519 = "ssh-ed25519"
SECURITY_KEY = "sk-ssh-ed25519" + "@" + "openssh.com"
HEX = re.compile(r"[0-9a-f]{64}")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
FINGERPRINT = re.compile(r"SHA256:[A-Za-z0-9+/]{43}")
INTENT_FIELDS = {"schema", "repo_scope", "task", "document", "version", "document_sha256",
                 "challenge", "baseline", "plan_binding"}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(",", ":"))


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for name, item in pairs:
        if name in value:
            raise ValueError("duplicate field")
        value[name] = item
    return value


def parse_object(text: str, limit: int, label: str) -> dict[str, Any]:
    try:
        if len(text.encode("utf-8")) > limit:
            raise ValueError("excessive input")
        value = json.loads(text, object_pairs_hook=_unique)
        if not isinstance(value, dict):
            raise ValueError("not an object")
        return value
    except (ValueError, RecursionError):
        raise WorkflowError(f"{label} is malformed or exceeds its size limit.") from None


def token(value: Any, pattern: re.Pattern[str] = IDENTIFIER) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _version(value: Any) -> bool:
    return type(value) is int and 0 < value < 2**63


def fields(value: Any, names: set[str]) -> bool:
    return isinstance(value, dict) and value.keys() == names


def _scope(value: Any) -> bool:
    return isinstance(value, str) and 0 < len(value) <= 256 and all(ch.isprintable() for ch in value)


def _baseline(value: Any) -> bool:
    return value is None or (fields(value, {"scope", "version", "manifest_sha256"})
                             and _scope(value["scope"]) and _version(value["version"])
                             and token(value["manifest_sha256"], HEX))


def _decision(value: Any) -> bool:
    if not isinstance(value, dict):
        return False
    keys = {"id", "class", "revision"}
    classification = value.get("class")
    if classification == "consequential":
        keys.update(("scope", "version"))
        if not (_scope(value.get("scope")) and _version(value.get("version"))):
            return False
    return (classification in ("delegated", "consequential") and fields(value, keys)
            and isinstance(value["id"], str) and re.fullmatch(r"ADR-[0-9]{1,12}", value["id"]) is not None
            and token(value["revision"], HEX))


def _plan(value: Any) -> bool:
    if not fields(value, {"spec_version", "spec_sha256", "decisions"}):
        return False
    decisions = value["decisions"]
    if not (isinstance(decisions, list) and len(decisions) <= 64 and all(map(_decision, decisions))):
        return False
    ids = [entry["id"] for entry in decisions]
    return ids == sorted(set(ids)) and _version(value["spec_version"]) and token(value["spec_sha256"], HEX)


def valid_intent(value: Any) -> bool:
    if not fields(value, INTENT_FIELDS):
        return False
    if not (type(value["schema"]) is int and value["schema"] == 1 and token(value["repo_scope"])
            and token(value["task"], SLUG_RE) and len(value["task"]) <= 60 and value["document"] in DOCUMENTS
            and _version(value["version"]) and token(value["document_sha256"], HEX) and token(value["challenge"], HEX)):
        return False
    if value["document"] == "spec":
        return _baseline(value["baseline"]) and value["plan_binding"] is None
    return value["baseline"] is None and _plan(value["plan_binding"])


def evidence_digest(evidence: Any) -> str:
    if not isinstance(evidence, str) or not 2 <= len(evidence.strip()) or len(evidence) > MAX_EVIDENCE:
        raise WorkflowError("Receipt requires the owner's exact approval words.")
    if any(not ch.isprintable() and ch not in "\n\t" for ch in evidence):
        raise WorkflowError("Approval words contain unsupported control characters.")
    try:
        raw = evidence.encode("utf-8")
    except UnicodeEncodeError:
        raise WorkflowError("Approval words are not valid UTF-8.") from None
    if len(raw) > MAX_EVIDENCE:
        raise WorkflowError("Approval words exceed the receipt limit.")
    assert_no_secrets(evidence, "the approval evidence")
    return digest(raw)


def reviewed_content(content: Any, expected: str) -> str:
    if (not isinstance(content, str) or len(content) > MAX_DOCUMENT
            or any(not ch.isprintable() and ch not in "\n\t" for ch in content)
            or len(content.splitlines()) > 1000):
        raise WorkflowError("The receipt document exceeds review bounds or contains unsafe characters.")
    try:
        raw = content.encode("utf-8")
    except UnicodeEncodeError:
        raise WorkflowError("The receipt document is not valid UTF-8.") from None
    if len(raw) > MAX_DOCUMENT or digest(raw) != expected:
        raise WorkflowError("The receipt document does not match the reviewed digest.")
    assert_no_secrets(content, "the review content")
    return content


class WireReader:
    def __init__(self, data: bytes):
        self.data = data
        self.offset = 0

    def take(self, size: int) -> bytes:
        end = self.offset + size
        if end > len(self.data):
            raise ValueError("incomplete SSH data")
        value = self.data[self.offset:end]
        self.offset = end
        return value

    def number(self) -> int:
        return struct.unpack(">I", self.take(4))[0]

    def string(self) -> bytes:
        return self.take(self.number())

    def finish(self) -> None:
        if self.offset != len(self.data):
            raise ValueError("trailing SSH data")


def key_fingerprint(blob: bytes) -> str:
    encoded = base64.b64encode(hashlib.sha256(blob).digest()).decode("ascii").rstrip("=")
    return "SHA256:" + encoded


def key_type(blob: bytes) -> str:
    reader = WireReader(blob)
    kind = reader.string().decode("ascii")
    if kind not in (ED25519, SECURITY_KEY) or len(reader.string()) != 32:
        raise ValueError("unsupported key")
    if kind == SECURITY_KEY:
        application = reader.string()
        if not application.startswith(b"ssh:") or len(application) > 255:
            raise ValueError("unsupported application")
    reader.finish()
    return kind


@dataclass(frozen=True)
class SSHSignature:
    key: bytes
    fingerprint: str
    kind: str
    user_present: bool


def read_signature(armor: Any) -> SSHSignature:
    try:
        if not isinstance(armor, str) or len(armor) > MAX_ARMOR or not armor.isascii():
            raise ValueError("invalid armor")
        lines = armor.split("\n")
        if (lines[0] != "-----BEGIN SSH SIGNATURE-----" or lines[-2:] != ["-----END SSH SIGNATURE-----", ""]
                or len(lines) < 4 or any(not line or len(line) > 76 for line in lines[1:-2])):
            raise ValueError("invalid armor")
        encoded = "".join(lines[1:-2])
        data = base64.b64decode(encoded, validate=True)
        if base64.b64encode(data).decode("ascii") != encoded:
            raise ValueError("noncanonical armor")
        reader = WireReader(data)
        if reader.take(6) != b"SSHSIG" or reader.number() != 1:
            raise ValueError("unsupported signature format")
        key = reader.string()
        kind = key_type(key)
        if reader.string() != NAMESPACE.encode("ascii") or reader.string() != b"" or reader.string() != b"sha512":
            raise ValueError("unsupported signature context")
        inner = WireReader(reader.string())
        if inner.string() != kind.encode("ascii") or len(inner.string()) != 64:
            raise ValueError("unsupported signature algorithm")
        present = False
        if kind == SECURITY_KEY:
            present = bool(inner.take(1)[0] & 1)
            inner.number()
        inner.finish()
        reader.finish()
        return SSHSignature(key, key_fingerprint(key), kind, present)
    except (ValueError, binascii.Error):
        raise WorkflowError("Malformed or unsupported signed approval receipt.") from None


def signature_metadata(signature: Any) -> bool:
    return (fields(signature, {"schema", "challenge", "principal", "key_fingerprint", "armor"})
            and type(signature["schema"]) is int and signature["schema"] == 1
            and token(signature["challenge"], HEX) and token(signature["principal"])
            and token(signature["key_fingerprint"], FINGERPRINT))


def has_signed_claim(record: dict[str, Any]) -> bool:
    return record.get("channel") in SIGNED_CHANNELS or "signature" in record


def approval_record_problems(record: dict[str, Any]) -> list[str]:
    """Validate channel and signature structure before any contextual verification."""
    channel = record.get("channel", "A0")
    if not has_signed_claim(record):
        if channel not in ("A0", "A1") or (channel == "A1" and record.get("approved_by") != "unverified operator"):
            return ["Invalid approval channel metadata."]
        return []
    signature: Any = record.get("signature")
    if (channel not in SIGNED_CHANNELS or not signature_metadata(signature)
            or record.get("approved_by") != signature["principal"]
            or not _version(record.get("version")) or not token(record.get("sha256"), HEX)):
        return ["Invalid signed approval metadata."]
    try:
        read_signature(signature["armor"])
        evidence_digest(record.get("evidence"))
    except WorkflowError as exc:
        return [str(exc)]
    return []


def payload(intent: dict[str, Any], channel: str, signature: dict[str, Any], evidence: str) -> str:
    if not valid_intent(intent) or channel not in SIGNED_CHANNELS:
        raise WorkflowError("Invalid signed approval context.")
    return canonical({**intent, "channel": channel, "principal": signature["principal"],
                      "key_fingerprint": signature["key_fingerprint"], "evidence_sha256": evidence_digest(evidence)})
