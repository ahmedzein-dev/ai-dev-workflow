"""Signed approval context and its verification, separate from evidence freshness."""
from __future__ import annotations

import base64
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Iterator, Optional

from aidw.core.approval_review import read_review_text
from aidw.errors import WorkflowError
from aidw.infra import approval_ssh
from aidw.infra.text import norm, sha256_text
from aidw.records.approval_receipts import (ED25519, NAMESPACE, SECURITY_KEY, WireReader, approval_record_problems,
                                          has_signed_claim, payload, read_signature, valid_intent)
from aidw.store import approval_trust
from aidw.store.approval_trust import EnrolledKey, TrustRegistry
from aidw.store.config import task_dir

# Only a read-only check call shares its immutable registry and per-document answers.
# Mutating gate callers always acquire a new registry through signed_problem.
_check_context: ContextVar[Optional[dict[str, Any]]] = ContextVar("signed_approval_check", default=None)


@contextmanager
def record_check_context() -> Iterator[None]:
    token = _check_context.set({"registry": None, "verified": {}})
    try:
        yield
    finally:
        _check_context.reset(token)


def intent_from_record(repo_scope: str, task: str, document: str, record: dict[str, Any],
                       challenge: str) -> dict[str, Any]:
    baseline = None
    plan_binding = None
    baseline_names = ("scope", "version", "manifest_sha256")
    if any(f"baseline_{key}" in record for key in baseline_names):
        if document != "spec" or not all(f"baseline_{key}" in record for key in baseline_names):
            raise WorkflowError("Approval receipt has inconsistent requirement baseline bindings.")
        baseline = {key: record[f"baseline_{key}"] for key in baseline_names}
    if document == "plan":
        decisions = record.get("decisions")
        if (not isinstance(decisions, list) or len(decisions) > 64
                or any(not isinstance(row, dict) or not isinstance(row.get("id"), str) for row in decisions)):
            raise WorkflowError("Approval receipt has invalid plan decision bindings.")
        plan_binding = {"spec_version": record.get("spec_version"), "spec_sha256": record.get("spec_sha256"),
                        "decisions": sorted(decisions, key=lambda row: row["id"])}
    intent = {"schema": 1, "repo_scope": repo_scope, "task": task, "document": document,
              "version": record.get("version"), "document_sha256": record.get("sha256"), "challenge": challenge,
              "baseline": baseline, "plan_binding": plan_binding}
    if not valid_intent(intent):
        raise WorkflowError("Approval receipt does not match valid document bindings.")
    return intent


def _eligible_signature(armor: str, key: EnrolledKey) -> None:
    signed = read_signature(armor)
    expected = SECURITY_KEY if key.channel == "A3" else ED25519
    if signed.fingerprint != key.fingerprint or signed.kind != expected:
        raise WorkflowError("Approval signature does not match the enrolled key.")
    if key.channel == "A3" and not signed.user_present:
        raise WorkflowError("A3 approval requires signed authenticator user presence.")


def verify(intent: dict[str, Any], record: dict[str, Any], registry: TrustRegistry) -> None:
    problems = approval_record_problems(record)
    if problems or not has_signed_claim(record):
        raise WorkflowError(problems[0] if problems else "The required approval has no signed receipt.")
    signature = record["signature"]
    key = registry.eligible(intent["repo_scope"], signature["principal"], signature["key_fingerprint"],
                            record["channel"])
    _eligible_signature(signature["armor"], key)
    approval_ssh.verify_message(payload(intent, record["channel"], signature, record["evidence"]),
                                signature["armor"], key.principal, key.public_key, NAMESPACE)


def signed_snapshot(repo: Path, task: str, document: str, record: dict[str, Any]) -> str:
    relative = f"approved/{document}.v{record['version']}.md"
    if record.get("snapshot") != relative:
        raise WorkflowError("Invalid signed approval snapshot reference.")
    snapshot = review_document(repo, task_dir(repo, task) / relative)
    if sha256_text(snapshot) != record["sha256"]:
        raise WorkflowError(f"The signed {document} snapshot changed. Review and renew approval.")
    return snapshot


def _signed_review(repo: Path, state: dict[str, Any], document: str, record: dict[str, Any],
                   context: Optional[dict[str, Any]]) -> tuple[Optional[str], Optional[str]]:
    try:
        issues = approval_record_problems(record)
        if issues:
            return issues[0], None
        snapshot = signed_snapshot(repo, state["id"], document, record)
        task = task_dir(repo, state["id"])
        current = review_document(repo, task / f"{document}.md")
        if sha256_text(current) != record["sha256"]:
            return f"The signed {document} document changed. Review and renew approval.", None
        registry = context["registry"] if context is not None else None
        if registry is None:
            registry = approval_trust.load_registry()
            if context is not None:
                context["registry"] = registry
        scope = registry.scope_for(repo)
        intent = intent_from_record(scope, state["id"], document, record, record["signature"]["challenge"])
        if document == "plan":
            spec = state["approvals"].get("spec") or {}
            if spec.get("version") != record["spec_version"] or spec.get("sha256") != record["spec_sha256"]:
                return "The signed plan binds a different spec version. Review and renew the plan approval.", None
        verify(intent, record, registry)
        if (signed_snapshot(repo, state["id"], document, record) != snapshot
                or review_document(repo, task / f"{document}.md") != current):
            return f"The signed {document} artifacts changed during verification. Review and renew approval.", None
        return None, snapshot
    except WorkflowError as exc:
        return str(exc), None
    except (OSError, ValueError, TypeError, KeyError):
        return "Signed approval could not be verified. Inspect the task and renew approval.", None


def signed_review(repo: Path, state: dict[str, Any], document: str) -> tuple[Optional[str], Optional[str]]:
    record = state["approvals"].get(document)
    if not record or not has_signed_claim(record):
        return None, None
    context = _check_context.get()
    key = (repo, state["id"], document)
    if context is not None and key in context["verified"]:
        return context["verified"][key]
    result = _signed_review(repo, state, document, record, context)
    if context is not None:
        context["verified"][key] = result
    return result


def check_encrypted_key(path: Path) -> None:
    """Require an encrypted OpenSSH key envelope for the configured A2 signer."""
    try:
        with path.open("rb") as handle:
            lines = handle.read(32 * 1024 + 1).splitlines()
        if (len(lines) < 3 or lines[0] != (b"-----BEGIN OPENSSH " + b"PRIVATE KEY-----")
                or lines[-1] != b"-----END OPENSSH PRIVATE KEY-----"):
            raise ValueError("missing key envelope")
        data = base64.b64decode(b"".join(lines[1:-1]), validate=True)
        reader = WireReader(data)
        if reader.take(15) != b"openssh-key-v1\0" or reader.string() == b"none" or reader.string() != b"bcrypt":
            raise ValueError("key is not passphrase protected")
    except (OSError, ValueError):
        raise WorkflowError("A2 requires an owner-controlled, passphrase-encrypted OpenSSH key.") from None


def owner_signature(intent: dict[str, Any], evidence: str, key: EnrolledKey, key_path: Path,
                    askpass: Optional[Path], registry: TrustRegistry) -> dict[str, Any]:
    if key.channel == "A2":
        if askpass is None:
            raise WorkflowError("A2 requires a protected owner askpass program.")
        check_encrypted_key(key_path)
    elif askpass is not None:
        raise WorkflowError("A3 uses the enrolled security key and requires an authenticator touch.")
    if registry.eligible(key.scope, key.principal, key.fingerprint, key.channel) != key:
        raise WorkflowError("The owner signing enrollment changed. Review the request again.")
    signature = {"schema": 1, "challenge": intent["challenge"], "principal": key.principal,
                 "key_fingerprint": key.fingerprint}
    signature["armor"] = approval_ssh.sign_message(payload(intent, key.channel, signature, evidence),
                                                   key_path, NAMESPACE, askpass)
    record = {"channel": key.channel, "signature": signature, "approved_by": key.principal,
              "evidence": evidence, "version": intent["version"], "sha256": intent["document_sha256"]}
    verify(intent, record, registry)
    return {"schema": 1, "intent": intent, "channel": key.channel, "evidence": evidence, "signature": signature}


def review_document(repo: Path, path: Path) -> str:
    return norm(read_review_text(repo, path))
