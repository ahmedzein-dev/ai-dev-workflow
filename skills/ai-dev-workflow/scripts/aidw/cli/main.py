"""Argument parser and entry point."""
from __future__ import annotations

import argparse
import sys
from functools import lru_cache
from typing import Optional, Sequence
from aidw import __version__
from aidw.agents.claude_hooks import cmd_hook
from aidw.cli.commands import cmd_amendment, cmd_approve, cmd_check, cmd_close, cmd_decision, cmd_depth, cmd_detect, cmd_discover, cmd_init, cmd_migrate, cmd_new, cmd_outcome, cmd_pause, cmd_plan_check, cmd_preflight, cmd_profiles, cmd_resume, cmd_review, cmd_run, cmd_scope, cmd_spec_check, cmd_stage, cmd_staleness, cmd_status, cmd_step, cmd_trust
from aidw.cli.questions import register as register_questions
from aidw.cli.requirements import register as register_requirements
from aidw.cli.topics import register as register_topics
from aidw.cli.constraints import register as register_constraints
from aidw.cli.objectives import register as register_objectives
from aidw.cli.trace import register as register_trace
from aidw.cli.generic_approvals import register as register_engineering_approvals
from aidw.cli.decisions import register as register_decisions
from aidw.constants import COMMIT_MODES, STAGES, TASK_TYPES
from aidw.core.depth import EXPERIENCE_OPTIONS
from aidw.core.guidance import refusal_text
from aidw.errors import WorkflowError


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repo", help="Path inside the project's git repository (default: current directory).")
    common.add_argument("--agent", help="Your agent name: claude-code, codex, gemini-cli, antigravity or other.")
    common.add_argument("--json", action="store_true", help="Machine-readable output where supported.")
    parser = argparse.ArgumentParser(
        prog="workflow.py", description="AIDevWorkflow engine for the ai-dev-workflow skill.",
        epilog="Stages: " + " → ".join(STAGES))
    parser.add_argument("--version", action="version", version=f"AIDevWorkflow {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", parents=[common], help="Set up AIDevWorkflow in a project (after asking the user).")
    p.add_argument("--discover", action="store_true",
                   help="Show the setup proposal (or the existing setup) without changing anything.")
    p.add_argument("--template", help="Template file path, or user:<name> from your private library.")
    p.add_argument("--rules", help="Template rules file (default: <template>.rules.json next to the template).")
    p.add_argument("--no-rules", action="store_true", help="Use structural checks only.")
    p.add_argument("--commit", choices=COMMIT_MODES, help="How task records are committed to git.")
    p.add_argument("--standards", help="Comma-separated engineering instruction files, e.g. CLAUDE.md,AGENTS.md.")
    p.add_argument("--config", help="JSON file with checks and rules to start from.")
    p.add_argument("--project-notes", help="Markdown file to use as .ai-dev-workflow/PROJECT.md.")
    p.add_argument("--project", help="Project name.")
    p.add_argument("--without-check", action="append", metavar="ID", help="Leave out a recommended check (repeatable).")
    p.add_argument("--add-check", action="append", metavar="ID=COMMAND", help="Add a check (repeatable).")
    p.add_argument("--update", action="store_true",
                   help="Change an existing setup: --commit, --standards, --template, --add-check, --without-check, "
                        "or a check's scope with --depends-on (and --toolchain, --env) and --evidence.")
    p.add_argument("--depends-on", action="append", metavar="ID=PATHS",
                   help="With --update: the paths or globs (comma-separated) a check depends on; results of that check "
                        "stay current while only other files change (needs --evidence; repeatable).")
    p.add_argument("--toolchain", action="append", metavar="ID=TOOLS",
                   help="With --update: tool names (from the environment table) whose recorded versions must not "
                        "differ for the check's result to stay current (repeatable).")
    p.add_argument("--env", action="append", metavar="ID=NAMES",
                   help="With --update: environment variable names that are inputs of the check (value never stored; "
                        "repeatable).")
    p.add_argument("--evidence", help="With --depends-on, --toolchain or --env: the owner's exact words approving the "
                                      "scope (recorded as an A0 attestation, not cryptographic proof).")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("new", parents=[common], help="Create a task (only after an explicit invocation).")
    p.add_argument("task")
    p.add_argument("--title", required=True)
    p.add_argument("--type", default="feature", choices=TASK_TYPES)
    p.add_argument("--invocation", required=True, help="The user's starting message; it must name ai-dev-workflow.")
    p.add_argument("--session", help="Agent session id (Claude Code: ${CLAUDE_SESSION_ID}).")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("status", parents=[common], help="List tasks, or show one task with its next step.")
    p.add_argument("task", nargs="?")
    p.add_argument("--details", action="store_true",
                   help="With a task: show the full approval, progress and warning details after the next action.")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("depth", parents=[common], help="Review or resolve the task's engineering depth.")
    p.add_argument("task")
    action = p.add_mutually_exclusive_group()
    action.add_argument("--observe", action="append", metavar="SIGNAL=EVIDENCE",
                        help="Record observed impact and risk (repeatable; replaces the previous observations).")
    action.add_argument("--resolve", choices=("L0", "L1", "L2", "L3"), help="Record an explicit depth decision.")
    action.add_argument("--experience", choices=EXPERIENCE_OPTIONS,
                        help="Request Quick, Standard or Deep using the same depth policy.")
    p.add_argument("--affected-path", action="append", default=[], help="Add an observed affected repository path.")
    p.add_argument("--topic", action="append", default=[], help="Add an applicable profile topic ID.")
    p.add_argument("--topic-na", action="append", default=[], metavar="ID=REASON",
                   help="Record that a profile topic does not apply, with the reason.")
    p.add_argument("--expect-revision", help="Depth revision shown by the previous review.")
    p.add_argument("--reason", help="Reason for the explicit resolution.")
    p.set_defaults(func=cmd_depth)

    p = sub.add_parser("migrate", parents=[common], help="Preview, apply or roll back a registered task-state migration.")
    p.add_argument("task")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="Apply a registered migration after reviewing the preview.")
    mode.add_argument("--rollback", metavar="BACKUP_ID", help="Restore a verified backup if no later state edit occurred.")
    p.set_defaults(func=cmd_migrate)

    p = sub.add_parser("discover", parents=[common], help="Record inspected files and the discovery summary.")
    p.add_argument("task")
    p.add_argument("--inspected", nargs="*", help="Paths you inspected (code, standards, related features).")
    p.add_argument("--summary", help="Goal, scope, exclusions and affected areas, in a few sentences.")
    p.add_argument("--repair-index", type=int, action="append", metavar="N",
                   help="Repair an invalid stored path at the given one-based position. Repeat for multiple paths.")
    p.add_argument("--replacement", action="append", metavar="PATH",
                   help="Replacement for each selected position. Omit to remove the selected entries.")
    p.set_defaults(func=cmd_discover)

    p = sub.add_parser("detect", parents=[common],
                       help="Report what the repository contains (databases, infrastructure, Docker, CI, "
                            "instruction files, tools); read-only.")
    p.set_defaults(func=cmd_detect)

    p = sub.add_parser("spec-check", parents=[common], help="Validate the spec against the template and its rules.")
    p.add_argument("task")
    p.set_defaults(func=cmd_spec_check)

    p = sub.add_parser("review", parents=[common], help="Record the spec review (judgment rules, flags, coverage).")
    p.add_argument("task")
    p.add_argument("--pass", dest="pass_", action="append", metavar="RULE", help="Mark a judgment rule reviewed and satisfied.")
    p.add_argument("--note", action="append", metavar="RULE=TEXT", help="Basis for a rule, e.g. J3=\"follows lib/x\".")
    p.add_argument("--dismiss", nargs=2, action="append", metavar=("FLAG", "REASON"), help="Dismiss a flag with a reason.")
    p.add_argument("--map", action="append", metavar="REQ=TARGETS", help="Coverage, e.g. FR-1=AC-1,DW-2 or FR-2=test:<name>.")
    p.add_argument("--question", action="append", metavar="KEY=VALUE", help="Edge-case question: KEY=EC-n or KEY=n/a:<reason>.")
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("plan-check", parents=[common], help="Validate plan.md against the plan template.")
    p.add_argument("task")
    p.set_defaults(func=cmd_plan_check)

    p = sub.add_parser("approve", parents=[common], help="Record the user's explicit approval of the spec or plan.")
    p.add_argument("task")
    p.add_argument("document", choices=("spec", "plan"))
    confirmation = p.add_mutually_exclusive_group(required=True)
    confirmation.add_argument("--interactive", action="store_true", help="Review and confirm locally (A1, unverified operator).")
    confirmation.add_argument("--evidence", help="The user's own words approving this version.")
    confirmation.add_argument("--check", action="store_true", help="Show approval readiness without recording anything.")
    p.add_argument("--by", help="Who approved, only if the user said so (default: user).")
    p.set_defaults(func=cmd_approve)

    p = sub.add_parser("amendment", parents=[common],
                       help="Preview what renewing an approved spec or plan changes (read-only).")
    p.add_argument("task")
    p.add_argument("document", choices=("spec", "plan"))
    p.set_defaults(func=cmd_amendment)

    p = sub.add_parser("staleness", parents=[common],
                       help="List decisions that need re-evaluation and approvals that lost validity (read-only).")
    p.add_argument("--task", help="Only this task's approvals.")
    p.set_defaults(func=cmd_staleness)

    p = sub.add_parser("stage", parents=[common], help="Move the task to another stage (prerequisites are checked).")
    p.add_argument("task")
    p.add_argument("stage")
    p.add_argument("--reason")
    p.set_defaults(func=cmd_stage)

    p = sub.add_parser("resume", parents=[common], help="Make a task active again for this session.")
    p.add_argument("task")
    p.add_argument("--session")
    p.set_defaults(func=cmd_resume)

    p = sub.add_parser("pause", parents=[common], help="Pause a task; its gates stop applying.")
    p.add_argument("task")
    p.add_argument("--reason")
    p.set_defaults(func=cmd_pause)

    p = sub.add_parser("preflight", parents=[common], help="Revalidate state and approvals before editing code.")
    p.add_argument("task")
    p.add_argument("--session")
    p.set_defaults(func=cmd_preflight)

    p = sub.add_parser("step", parents=[common], help="Record progress on an approved plan step.")
    p.add_argument("task")
    p.add_argument("step")
    p.add_argument("status", choices=("done", "in-progress", "todo"))
    p.add_argument("--files", help="Comma-separated files (default: files changed since the last checkpoint).")
    p.add_argument("--note")
    p.set_defaults(func=cmd_step)

    p = sub.add_parser("run", parents=[common], help="Run a configured check and record the evidence.")
    p.add_argument("task")
    p.add_argument("check")
    p.add_argument("extra", nargs="*", help="After --: extra arguments, or a command for an ad-hoc check.")
    p.add_argument("--baseline", action="store_true", help="Record analyzer issues that exist before the task's changes.")
    p.add_argument("--force", action="store_true")
    p.add_argument("--blocked", metavar="REASON", help="Record that the check cannot run here, and why.")
    p.add_argument("--not-applicable", metavar="REASON", help="Record that a conditional check does not apply, and why.")
    p.add_argument("--keep-log", action="store_true",
                   help="Keep redacted output from a command result outside the project. Excludes built-in, baseline, blocked and not-applicable runs.")
    p.add_argument("--also", metavar="TASKS",
                   help="Run the check once and record the result in these tasks too (comma-separated); each task is "
                        "validated before and under its own lock before its entry is recorded.")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("trust", parents=[common],
                       help="Review, confirm or revoke the check commands the owner trusts on this machine.")
    p.add_argument("--check", metavar="ID", help="Review a configured check, with the runtime arguments after --.")
    p.add_argument("--command", action="store_true", help="Review a supplemental command, given after --.")
    p.add_argument("--confirm", metavar="FINGERPRINT", help="Confirm exactly what the review with this fingerprint printed.")
    p.add_argument("--interactive", action="store_true", help="Confirm locally (A1, unverified operator).")
    p.add_argument("--evidence", help="The owner's own words confirming this review (A0, agent-recorded).")
    p.add_argument("--accept-reinterpretation", action="store_true",
                   help="The owner read both meanings of a Windows command whose quoting meaning changed.")
    p.add_argument("--revoke", metavar="CHECK_OR_IDENTITY", help="Remove the confirmations of a check or identity prefix.")
    p.add_argument("extra", nargs="*", help="After --: the runtime arguments or the supplemental command, verbatim.")
    p.set_defaults(func=cmd_trust)

    p = sub.add_parser("scope", parents=[common], help="Show the task's changes vs. pre-existing work.")
    p.add_argument("task")
    p.add_argument("--exclude", nargs="*", help="Files the user confirmed are unrelated to the task.")
    p.add_argument("--reason")
    p.set_defaults(func=cmd_scope)

    p = sub.add_parser("decision", parents=[common], help="Record a user decision with their words.")
    p.add_argument("task")
    p.add_argument("--text")
    p.add_argument("--evidence")
    p.add_argument("--check", action="store_true", help="Show decision recording syntax without writing anything.")
    p.add_argument("--by")
    p.set_defaults(func=cmd_decision)

    p = sub.add_parser("check", parents=[common], help="Validate records (all tasks, or one).")
    p.add_argument("task", nargs="?")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("outcome", parents=[common], help="Highest final status the evidence allows, and why.")
    p.add_argument("task")
    p.set_defaults(func=cmd_outcome)

    p = sub.add_parser("close", parents=[common], help="Close the task with the status written in report.md.")
    p.add_argument("task")
    p.set_defaults(func=cmd_close)

    p = sub.add_parser("hook", help="Agent hook entry points (used by the skill's Claude Code hooks).")
    p.add_argument("name", choices=("claude-pre-edit", "claude-prompt"))
    p.set_defaults(func=cmd_hook)
    p = sub.add_parser("profiles", parents=[common], help="Review and explicitly confirm project profiles.")
    p.add_argument("--profile", action="append", default=[], help="Profile ID in the exact selection (repeatable).")
    p.add_argument("--confirm", help="Confirmation fingerprint printed by the review.")
    p.set_defaults(func=cmd_profiles)

    register_questions(sub, common)
    register_topics(sub, common)
    register_requirements(sub, common)
    register_constraints(sub, common)
    register_objectives(sub, common)
    register_trace(sub, common)
    register_engineering_approvals(sub, common)
    register_decisions(sub, common)
    return parser


@lru_cache(maxsize=1)
def _cli_parser() -> argparse.ArgumentParser:
    """Reuse the fixed command grammar when this process handles more than one invocation."""
    return build_parser()


def main(argv: Optional[Sequence[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(errors="replace")
            except (ValueError, OSError):
                pass
    parser = _cli_parser()
    raw = list(argv) if argv is not None else sys.argv[1:]
    args = parser.parse_args(argv)
    # argparse can return an action's default list by reference when the option is omitted.
    for name, value in vars(args).items():
        if isinstance(value, list):
            setattr(args, name, value.copy())
    args.had_delimiter = "--" in raw
    if hasattr(args, "extra") and args.had_delimiter:
        # Everything after the first delimiter is data, verbatim. Taken from the raw command line so a literal "--" as
        # the first runtime argument survives (the parser drops one, and which one varies by Python version).
        args.extra = raw[raw.index("--") + 1:]
    try:
        return int(args.func(args) or 0)
    except WorkflowError as exc:
        print(refusal_text(exc), file=sys.stderr)
        return exc.code
