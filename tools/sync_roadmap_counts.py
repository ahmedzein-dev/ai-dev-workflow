#!/usr/bin/env python3
"""Synchronize or check the current roadmap counters; historical entries are immutable."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
FOLDER = "docs/roadmap/"
DATA = "roadmap-data.js"
FEATURE = re.compile(r"F(\d+)\.\d+\.\d+\Z")


def _features(text: str) -> dict[str, dict[str, Any]]:
    payload = json.loads(text[text.index("{", text.index("window.ROADMAP")):text.rindex("}") + 1])
    features: dict[str, dict[str, Any]] = {}
    for phase in payload["phases"]:
        for epic in phase["epics"]:
            for feature in epic["features"]:
                ident = feature["id"]
                if not FEATURE.fullmatch(ident) or ident in features:
                    raise ValueError("Invalid or duplicate roadmap feature ID.")
                features[ident] = feature
    return features


def _section(text: str, pattern: str, replacement: Any) -> str:
    updated, count = re.subn(pattern, replacement, text, flags=re.M)
    if not count:
        raise ValueError(f"A current roadmap counter is missing: {pattern}")
    return updated


def synchronized(read: Callable[[str], str]) -> dict[str, str]:
    data = read(DATA)
    features = _features(data)
    finished: Counter[int] = Counter()
    totals: Counter[int] = Counter()
    mvp_done: Counter[int] = Counter()
    mvp_totals: Counter[int] = Counter()
    for ident, feature in features.items():
        number = int(ident.split(".")[0][1:])
        done = feature["st"] == "done"
        totals[number] += 1
        finished[number] += int(done)
        if feature.get("mvp"):
            mvp_totals[number] += 1
            mvp_done[number] += int(done)
    done_mvp, all_mvp = sum(mvp_done.values()), sum(mvp_totals.values())
    fraction = f"{done_mvp} / {all_mvp}"
    data = _section(data, r"(mvp: part of the Practical MVP of )\d+( features)", rf"\g<1>{all_mvp}\2")
    for prefix in ("Default Practical MVP ", "النطاق العملي "):
        data = _section(data, rf"({prefix})\d+ / \d+", rf"\g<1>{fraction}")

    def phase_row(match: re.Match[str]) -> str:
        number = int(match[1])
        mvp = f"{mvp_done[number]} / {mvp_totals[number]}" if mvp_totals[number] else "—"
        return f"| {number} | {finished[number]} / {totals[number]} | {mvp} |"

    progress = read("PROGRESS.md")
    now, sep, history = progress.partition("## Log\n")
    if not sep:
        raise ValueError("PROGRESS.md has no Log section.")
    now = _section(now, r"(\| MVP progress \| \*\*)\d+ / \d+(\*\*)", rf"\g<1>{fraction}\2")
    now = _section(now, r"^\| (\d+) \| \d+ / \d+ \| (?:—|\d+ / \d+) \|", phase_row)
    log_summary = f"<!-- current-roadmap-count --> Current Practical MVP: {fraction}.\n"
    if history.startswith("<!-- current-roadmap-count -->"):
        history = _section(history, r"^<!-- current-roadmap-count --> [^\n]*\n", lambda _: log_summary)
    else:
        history = log_summary + history
    handover = _section(read("HANDOVER.md"),
                        r"(\| Roadmap \| \d+ phases, \*\*)\d+(\*\* features; \*\*Practical MVP )\d+"
                        r"(\*\* \()\d+ completed, \d+ remaining\)",
                        rf"\g<1>{len(features)}\g<2>{all_mvp}\g<3>{done_mvp} completed, {all_mvp - done_mvp} remaining)")
    master = _section(read("MASTER_ROADMAP.md"), r"(Practical MVP of \*\*)\d+( features\*\*)", rf"\g<1>{all_mvp}\2")
    return {DATA: data, "PROGRESS.md": now + sep + history, "HANDOVER.md": handover, "MASTER_ROADMAP.md": master}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--write", action="store_true", help="Update derived counts.")
    modes.add_argument("--staged", action="store_true", help="Check exactly what is in the Git index.")
    parser.add_argument("--root", default=ROOT, type=Path)
    args = parser.parse_args()
    seen: dict[str, str] = {}

    def read(name: str) -> str:
        if args.staged:
            command = ["git", "show", ":" + FOLDER + name]
            blob = subprocess.run(command, cwd=args.root, capture_output=True, check=True).stdout
            data = blob.decode("utf-8").replace("\r\n", "\n")
        else:
            data = (args.root / FOLDER / name).read_text(encoding="utf-8")
        seen[name] = data
        return data

    try:
        expected = synchronized(read)
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f"Roadmap counters could not be derived: {exc}")
        return 1
    changed = [name for name in expected if seen[name] != expected[name]]
    if args.write:
        for name in changed:
            (args.root / FOLDER / name).write_text(expected[name], encoding="utf-8")
    elif changed:
        print("Roadmap count drift: " + ", ".join(changed) + ". Run python3 tools/sync_roadmap_counts.py --write.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
