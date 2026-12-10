"""Detached receipt commands. The owner signer never executes candidate content."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import stat
import sys

from aidw import api
from aidw.adapters.safe_manifest import read_manifest
from aidw.cli.commands import repo_arg
from aidw.core import approval_trust
from aidw.errors import WorkflowError
from aidw.infra.approval_platform import protected_posix_file, protected_windows_path
from aidw.infra.text import agent_name
from aidw.records.approval_receipts import (DOCUMENTS, MAX_EVIDENCE, MAX_REQUEST, MAX_RESPONSE, canonical,
                                          fields, parse_object, reviewed_content, valid_intent)
from aidw.store.approval_trust import load_registry


def _read_exchange(path: Path, limit: int) -> str:
    try:
        raw = read_manifest(path.parent.resolve(), path.name, limit, errors="strict", normalize=False)
        if raw is not None:
            return raw
    except (OSError, ValueError):
        pass
    raise WorkflowError("Receipt exchange requires a bounded, readable UTF-8 regular file.")


def _write_exchange(path: Path, data: dict, limit: int) -> None:
    raw = canonical(data).encode("ascii")
    if len(raw) > limit:
        raise WorkflowError("Receipt exchange output exceeds its size limit.")
    try:
        # Exclusive creation preserves any previous file and never replaces a symlink.
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0),
                               0o600), "wb") as handle:
            handle.write(raw)
    except OSError:
        raise WorkflowError("Could not create receipt output. Choose a new path outside the tracked files.") from None


def _owner_file(name: str, *, private: bool) -> Path:
    path = Path(name)
    try:
        if not path.is_absolute() or ".." in path.parts:
            raise OSError
        if os.name == "posix":
            with protected_posix_file(path, (0, os.getuid())) as fd:
                info = os.fstat(fd)
                if private and (info.st_uid != os.getuid() or info.st_mode & 0o077):
                    raise OSError
                if not private and not info.st_mode & stat.S_IXUSR:
                    raise OSError
        else:
            protected_windows_path(path, directory=False, account=True, private=private)
        return path
    except (OSError, WorkflowError):
        raise WorkflowError("Use an absolute, protected owner-only key path and an eligible owner prompt.") from None


def cmd_prepare(args: argparse.Namespace) -> int:
    request = api.receipt_prepare(repo=repo_arg(args), task=args.task, document=args.document,
                                  agent=agent_name(args), renew=args.renew)
    _write_exchange(Path(args.out), request, MAX_REQUEST)
    print("Approval request prepared. Transfer it to the independent owner signer.")
    return 0


def cmd_sign(args: argparse.Namespace) -> int:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise WorkflowError("Receipt signing requires the owner's interactive terminal.")
    request = parse_object(_read_exchange(Path(args.request), MAX_REQUEST), MAX_REQUEST, "Approval request")
    if (not fields(request, {"schema", "intent", "content"}) or type(request["schema"]) is not int
            or request["schema"] != 1 or not valid_intent(request["intent"])):
        raise WorkflowError("The approval request is malformed.")
    intent = request["intent"]
    if (intent["repo_scope"], intent["task"], intent["document"]) != (args.scope, args.task, args.document):
        raise WorkflowError("The request does not match the independently selected owner target.")
    content = reviewed_content(request["content"], intent["document_sha256"])
    registry = load_registry()
    registered = registry.signing_key(args.scope, args.principal, args.fingerprint)
    key_path = _owner_file(args.key, private=True)
    askpass = _owner_file(args.askpass, private=False) if args.askpass else None
    print(f"Review {intent['repo_scope']} / {intent['task']} / {intent['document']} v{intent['version']}")
    print(f"Document SHA-256 {intent['document_sha256']}")
    print(f"Signer {registered.principal}, channel {registered.channel}")
    print("Prerequisite bindings " + canonical({"baseline": intent["baseline"], "plan": intent["plan_binding"]}))
    for line in content.splitlines():
        print("| " + line)
    confirmation = "approve " + intent["document_sha256"]
    try:
        if input(f"Type {confirmation} to confirm this exact review: ") != confirmation:
            raise WorkflowError("Receipt signing cancelled.")
        print("Enter your exact approval words on one line: ", end="", flush=True)
        evidence = sys.stdin.readline(MAX_EVIDENCE + 2).removesuffix("\n")
        if len(evidence) > MAX_EVIDENCE:
            raise WorkflowError("Approval words exceed the receipt limit.")
    except (EOFError, KeyboardInterrupt):
        raise WorkflowError("Receipt signing cancelled.") from None
    fresh = load_registry()
    if fresh.revision != registry.revision:
        raise WorkflowError("Approval enrollment changed during review. Start the review again.")
    response = approval_trust.owner_signature(intent, evidence, registered, key_path, askpass, fresh)
    _write_exchange(Path(args.out), response, MAX_RESPONSE)
    print("Detached approval signed. Return the response for verification and import.")
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    result = api.receipt_import(repo=repo_arg(args), task=args.task, document=args.document, agent=agent_name(args),
                                response=_read_exchange(Path(args.response), MAX_RESPONSE))
    print(result["message"])
    return 0


def register(sub: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    parser = sub.add_parser("receipt", help="Prepare, sign or import a detached task approval receipt.")
    actions = parser.add_subparsers(dest="receipt_action", required=True)
    prepare = actions.add_parser("prepare", parents=[common], help="Prepare a request for independent owner review.")
    prepare.add_argument("task")
    prepare.add_argument("document", choices=DOCUMENTS)
    prepare.add_argument("--out", required=True)
    prepare.add_argument("--renew", action="store_true", help="Replace the prior outstanding signing request.")
    prepare.set_defaults(func=cmd_prepare)
    signer = actions.add_parser("sign", help="Review and sign in the independent owner environment.")
    signer.add_argument("request")
    signer.add_argument("--out", required=True)
    signer.add_argument("--scope", required=True, help="Repository scope independently selected by the owner.")
    signer.add_argument("--task", required=True, help="Task independently selected by the owner.")
    signer.add_argument("--document", required=True, choices=DOCUMENTS)
    signer.add_argument("--principal", required=True, help="Owner's protected enrollment alias.")
    signer.add_argument("--fingerprint", help="Select one enrolled key when rotating keys.")
    signer.add_argument("--key", required=True, help="Absolute path to the owner's private key or hardware handle.")
    signer.add_argument("--askpass", help="Absolute path to the owner-controlled passphrase prompt for A2.")
    signer.set_defaults(func=cmd_sign, json=False, agent=None)
    importer = actions.add_parser("import", parents=[common], help="Verify and record the returned approval.")
    importer.add_argument("task")
    importer.add_argument("document", choices=DOCUMENTS)
    importer.add_argument("response")
    importer.set_defaults(func=cmd_import)
