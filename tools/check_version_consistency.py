#!/usr/bin/env python3
"""Read-only version checks for a source checkout or disposable installation."""
from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:\.dev[0-9]+)?\Z", re.ASCII)
HEADING = re.compile(r"^##[ \t]+(?:\[)?([0-9]+\.[0-9]+\.[0-9]+(?:\.dev[0-9]+)?)(?:\])?(?:[ \t]+.*)?$", re.M)
METADATA = re.compile(r'^  version:\s*["\']([^"\'\r\n]+)["\']\s*$', re.M)


def source_version(skill: Path) -> str:
    path = skill / "scripts" / "aidw" / "__init__.py"
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError as exc:
        raise ValueError("aidw.__version__: malformed source") from exc
    values = [node.value.value for node in tree.body if isinstance(node, ast.Assign)
              and any(isinstance(target, ast.Name) and target.id == "__version__" for target in node.targets)
              and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)]
    if len(values) != 1 or not VERSION.fullmatch(values[0]):
        raise ValueError("aidw.__version__: missing or malformed canonical version")
    return values[0]


def metadata_version(skill: Path) -> str:
    body = (skill / "SKILL.md").read_text(encoding="utf-8")
    if not body.startswith("---\n") or "\n---\n" not in body[4:]:
        raise ValueError("SKILL.md metadata: missing frontmatter")
    front = body[4:body.index("\n---\n", 4)]
    values = METADATA.findall(front)
    if len(values) != 1 or not VERSION.fullmatch(values[0]):
        raise ValueError("SKILL.md metadata: missing or malformed version")
    return values[0]


def check_skill(skill: Path) -> str:
    canonical = source_version(skill)
    metadata = metadata_version(skill)
    if metadata != canonical:
        raise ValueError("aidw.__version__ and SKILL.md metadata disagree")
    proc = subprocess.run([sys.executable, str(skill / "scripts" / "workflow.py"), "--version"],
                          capture_output=True, text=True, check=False)
    if proc.returncode != 0 or proc.stdout.strip() != f"AIDevWorkflow {canonical}":
        raise ValueError("workflow.py --version disagrees with aidw.__version__")
    return canonical


def check_manifest(skill: Path, version: str) -> None:
    path = skill / ".aidw-install.json"
    if not path.is_file():
        raise ValueError(".aidw-install.json: installed manifest missing")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError) as exc:
        raise ValueError(".aidw-install.json: invalid manifest") from exc
    if (not isinstance(manifest, dict) or manifest.get("skill") != "ai-dev-workflow"
            or manifest.get("mode") != "copy" or not isinstance(manifest.get("files"), dict)
            or manifest.get("version") != version):
        raise ValueError(".aidw-install.json version or schema disagrees with installed skill")


def check_changelog(root: Path, version: str, release: bool) -> None:
    text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    if release:
        section = re.search(r"^##[ \t]+Unreleased[ \t]*$(.*?)(?=^##[ \t]|\Z)", text, re.M | re.S)
        if section and section.group(1).strip():
            raise ValueError("CHANGELOG.md: Unreleased changes remain; release heading is not current")
        headings = HEADING.findall(text)
        if headings.count(version) != 1:
            raise ValueError("CHANGELOG.md: release heading missing or duplicated for aidw.__version__")
    elif not re.search(r"^##[ \t]+Unreleased[ \t]*$", text, re.M):
        raise ValueError("CHANGELOG.md: development section Unreleased is missing")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--release", action="store_true", help="require a matching released-version heading")
    parser.add_argument("--release-version", help="owner-selected release candidate version (required with --release)")
    parser.add_argument("--installed", type=Path, help="also check a disposable installed skill copy")
    args = parser.parse_args(argv)
    try:
        if args.release:
            if (not args.release_version or not VERSION.fullmatch(args.release_version)
                    or ".dev" in args.release_version):
                raise ValueError("--release-version: a valid owner-selected released version is required")
        elif args.release_version:
            raise ValueError("--release-version requires --release")
        skill = args.root / "skills" / "ai-dev-workflow"
        version = check_skill(skill)
        if args.release and args.release_version != version:
            raise ValueError("--release-version disagrees with aidw.__version__")
        check_changelog(args.root, version, args.release)
        if args.installed:
            installed = check_skill(args.installed)
            check_manifest(args.installed, installed)
            if installed != version:
                raise ValueError("installed skill version disagrees with aidw.__version__")
    except (OSError, SyntaxError, ValueError) as exc:
        # Diagnostics identify the surface; never print untrusted contents or local paths.
        message = str(exc) if isinstance(exc, ValueError) else "version source could not be read"
        print(f"Version check failed: {message}", file=sys.stderr)
        return 1
    print(f"Version check passed: {version} ({'release' if args.release else 'development'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
