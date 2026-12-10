"""Load the owner-administered approval trust registry without candidate input."""
from __future__ import annotations

import base64
from dataclasses import dataclass
import os
from pathlib import Path
import sys
from typing import Optional

from aidw.errors import WorkflowError
from aidw.infra.approval_platform import TRUST_REFUSAL, protected_posix_file, read_windows_trust
from aidw.records.approval_receipts import (ED25519, FINGERPRINT, MAX_TRUST, NAMESPACE, SECURITY_KEY, digest, fields,
                                          key_fingerprint, key_type, parse_object, token)

POSIX_TRUST = Path("/etc/aidw/approval-trust.json")
DARWIN_TRUST = Path("/private/etc/aidw/approval-trust.json")
MAX_KEYS = 256
CLASSES = {"owner-passphrase": ("A2", ED25519), "owner-hardware": ("A3", SECURITY_KEY)}


@dataclass(frozen=True)
class EnrolledKey:
    scope: str
    principal: str
    fingerprint: str
    public_key: str
    channel: str


@dataclass(frozen=True)
class TrustRegistry:
    checkouts: dict[str, str]
    signers: dict[tuple[str, str, str], EnrolledKey]
    revoked: frozenset[str]
    revision: str

    def scope_for(self, root: Path) -> str:
        scope = self.checkouts.get(os.path.normcase(str(root.resolve())))
        if not scope:
            raise WorkflowError("This checkout is not bound to a protected receipt scope. Ask the trust administrator.")
        return scope

    def eligible(self, scope: str, principal: str, fingerprint: str, channel: str) -> EnrolledKey:
        if fingerprint in self.revoked:
            raise WorkflowError("Approval signing key is revoked. Review again with an eligible key.")
        key = self.signers.get((scope, principal, fingerprint))
        if key is None or key.channel != channel:
            raise WorkflowError("Approval signer or custody is not enrolled for this scope and channel.")
        return key

    def signing_key(self, scope: str, principal: str, fingerprint: Optional[str]) -> EnrolledKey:
        matches = [key for key in self.signers.values() if key.scope == scope and key.principal == principal
                   and (fingerprint is None or key.fingerprint == fingerprint) and key.fingerprint not in self.revoked]
        if len(matches) != 1:
            raise WorkflowError("Select one eligible enrolled owner key for this receipt target.")
        return matches[0]


def _bound_checkouts(value: object) -> dict[str, str]:
    if not isinstance(value, dict) or len(value) > MAX_KEYS:
        raise ValueError("invalid checkouts")
    checkouts = {}
    for path, scope in value.items():
        if (not isinstance(path, str) or not path or any(not ch.isprintable() for ch in path)
                or not Path(path).is_absolute() or os.path.normpath(path) != path or not token(scope)):
            raise ValueError("invalid checkout scope")
        normalized = os.path.normcase(path)
        if normalized in checkouts:
            raise ValueError("duplicate checkout")
        checkouts[normalized] = scope
    return checkouts


def _enrolled_keys(value: object) -> dict[tuple[str, str, str], EnrolledKey]:
    if not isinstance(value, list) or len(value) > MAX_KEYS:
        raise ValueError("invalid signers")
    signers = {}
    scoped_keys: set[tuple[str, str]] = set()
    for row in value:
        if (not fields(row, {"repo_scope", "principal", "public_key", "fingerprint", "custody"})
                or not token(row["repo_scope"]) or not token(row["principal"])
                or not token(row["fingerprint"], FINGERPRINT) or not isinstance(row["custody"], str)
                or row["custody"] not in CLASSES):
            raise ValueError("invalid signer")
        scope, fingerprint = row["repo_scope"], row["fingerprint"]
        channel, expected = CLASSES[row["custody"]]
        public_key = row["public_key"]
        if not isinstance(public_key, str) or len(public_key) > 1024:
            raise ValueError("invalid public key")
        label, encoded = public_key.split(" ")
        blob = base64.b64decode(encoded, validate=True)
        if (key_type(blob) != expected or label != expected or base64.b64encode(blob).decode() != encoded
                or key_fingerprint(blob) != fingerprint or (scope, fingerprint) in scoped_keys):
            raise ValueError("ambiguous or invalid public key")
        key = EnrolledKey(scope, row["principal"], fingerprint, public_key, channel)
        scoped_keys.add((scope, fingerprint))
        signers[(scope, key.principal, fingerprint)] = key
    return signers


def parse_registry(raw: bytes) -> TrustRegistry:
    try:
        if len(raw) > MAX_TRUST:
            raise ValueError("oversized trust manifest")
        value = parse_object(raw.decode("utf-8"), MAX_TRUST, "Approval trust")
        if (not fields(value, {"schema", "namespace", "checkouts", "signers", "revoked_fingerprints"})
                or type(value["schema"]) is not int or value["schema"] != 1 or value["namespace"] != NAMESPACE):
            raise ValueError("invalid trust manifest")
        revoked = value["revoked_fingerprints"]
        if (not isinstance(revoked, list) or len(revoked) > 2048
                or not all(token(key, FINGERPRINT) for key in revoked) or len(set(revoked)) != len(revoked)):
            raise ValueError("invalid revocation list")
        return TrustRegistry(_bound_checkouts(value["checkouts"]), _enrolled_keys(value["signers"]),
                             frozenset(revoked), digest(raw))
    except (ValueError, WorkflowError):
        raise WorkflowError(TRUST_REFUSAL) from None


def load_registry() -> TrustRegistry:
    try:
        if os.name == "nt":
            return parse_registry(read_windows_trust(MAX_TRUST))
        path = DARWIN_TRUST if sys.platform == "darwin" else POSIX_TRUST
        with protected_posix_file(path) as fd:
            with os.fdopen(os.dup(fd), "rb") as handle:
                return parse_registry(handle.read(MAX_TRUST + 1))
    except (OSError, AttributeError, NotImplementedError):
        raise WorkflowError(TRUST_REFUSAL) from None
