"""Project configuration, template rules and the private template library."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from aidw.constants import RECORDS, SLUG_RE, TEMPLATES_DIR
from aidw.errors import WorkflowError
from aidw.infra.text import load_json
from aidw.infra.secrets import assert_record_privacy


def records_dir(repo: Path) -> Path:
    return repo / RECORDS


def task_dir(repo: Path, slug: str) -> Path:
    if not isinstance(slug, str) or not SLUG_RE.fullmatch(slug) or len(slug) > 60:
        raise WorkflowError("Invalid task ID.")
    return records_dir(repo) / "tasks" / slug


def config_path(repo: Path) -> Path:
    return records_dir(repo) / "config.json"


def validate_check_id(value: Any) -> None:
    if not isinstance(value, str):
        raise WorkflowError("Check IDs must be text.")
    assert_record_privacy(value, "the check name")
    if not SLUG_RE.fullmatch(value):
        raise WorkflowError("Check IDs must use lowercase letters, digits and single hyphens.")


def validate_check_name(value: Any) -> None:
    if (not isinstance(value, str) or not value or value != value.strip()
            or not value.isprintable() or "|" in value):
        raise WorkflowError("Check names must be printable text without table separators or outer whitespace.")
    assert_record_privacy(value, "the check name")


def validate_checks(value: Any) -> None:
    if not isinstance(value, list):
        raise WorkflowError("The configured check list must be an array.")
    seen = set()
    for check in value:
        if not isinstance(check, dict):
            raise WorkflowError("A configured check must be an object.")
        check_id = check.get("id")
        validate_check_id(check_id)
        name = check.get("name", check_id)
        if not isinstance(name, str) or not name or not name.isprintable() or "|" in name:
            raise WorkflowError("A check display name must be printable text without table separators.")
        assert_record_privacy(name, "the check display name")
        if check_id in seen:
            raise WorkflowError("Configured check IDs must be unique.")
        seen.add(check_id)


def load_config(repo: Path) -> Dict[str, Any]:
    path = config_path(repo)
    if not path.exists():
        raise WorkflowError(
            "This project has no AIDevWorkflow setup yet (.ai-dev-workflow/config.json). Run `workflow.py init "
            "--discover`, agree the setup with the user, then run `workflow.py init`.")
    try:
        cfg = load_json(path)
    except json.JSONDecodeError as exc:
        raise WorkflowError(f"{path} is not valid JSON: {exc}") from exc
    if cfg.get("schema") != 1:
        raise WorkflowError(f"{path} has an unsupported schema; expected 1.")
    if not isinstance(cfg.get("records"), dict) or cfg["records"].get("commit") not in ("none", "all", "config-only"):
        raise WorkflowError("Missing or uncertain project records privacy policy.")
    validate_checks(cfg.get("checks", []))
    return cfg


def library_dir() -> Path:
    env = os.environ.get("AI_DEV_WORKFLOW_HOME")
    return Path(env).expanduser() if env else Path.home() / ".ai-dev-workflow"


def load_rules(repo: Path, cfg: Dict[str, Any]) -> Tuple[Dict[str, Any], Optional[str]]:
    rel = cfg.get("spec_rules")
    if not rel:
        return {}, None
    if not isinstance(rel, str) or Path(rel).is_absolute() or ".." in Path(rel).parts or not rel.startswith(".ai-dev-workflow/"):
        raise WorkflowError("Unsafe configured template path.")
    path = repo / rel
    if not path.exists():
        raise WorkflowError(f"The configured template rules file {rel} is missing.")
    try:
        rules = load_json(path)
    except json.JSONDecodeError as exc:
        raise WorkflowError(f"{rel} is not valid JSON: {exc}") from exc
    if rules.get("schema") != 1:
        raise WorkflowError(f"{rel} has an unsupported schema; expected 1.")
    return rules, rel


def template_path(repo: Path, cfg: Dict[str, Any]) -> Path:
    rel = cfg.get("spec_template")
    if not rel:
        raise WorkflowError("No specification template is configured. Ask the user which template to use; never invent one.")
    if not isinstance(rel, str) or Path(rel).is_absolute() or ".." in Path(rel).parts or not rel.startswith(".ai-dev-workflow/"):
        raise WorkflowError("Unsafe configured template path.")
    path = repo / rel
    if not path.exists():
        raise WorkflowError(
            f"The configured specification template {rel} is missing. Ask the user which template to use; never invent one.")
    return path


def record_template(name: str) -> Path:
    path = TEMPLATES_DIR / name
    if not path.exists():
        raise WorkflowError(f"The skill installation is incomplete: {path} is missing. Reinstall the skill.", 3)
    return path
