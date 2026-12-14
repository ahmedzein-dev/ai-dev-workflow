"""Roadmap consistency (D-047): the Practical MVP set, derived counts, documented counts and dependency order.

Counts come from the feature statuses, so completing a feature needs no change here.
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROADMAP = ROOT / "docs" / "roadmap"
FEATURE = re.compile(r"F(\d+)\.(\d+)\.(\d+)\Z")
EPIC = re.compile(r"E(\d+)\.(\d+)\Z")

# Fixed by D-047 (owner decision 2026-12-06). Completion status is not part of this definition.
COMPLETED_AT_RECONCILIATION = (
    "F1.0.1 F1.0.2 F1.0.3 F1.0.4 F1.0.5 F1.0.6 F1.1.1 F1.2.1 F1.7.3 F2.1.1 F2.3.1 F2.6.1 F2.7.1 F3.1.1 F3.1.2 "
    "F3.2.1 F3.3.1 F3.3.2 F3.3.3 F3.3.4 F3.4.1 F4.1.1 F4.3.1 F4.3.3").split()
BUNDLES = (
    "F2.7.2 F1.1.2 F1.7.1 F1.7.2 F3.1.3 F3.2.2 F4.1.2 F4.1.3 F4.1.4 F4.2.2 F4.4.1 F4.4.2 F5.5.1 "
    "F2.7.3 F4.2.1 F4.3.2 F4.3.4 F5.1.1 F5.1.2 F5.2.1 F5.2.2 F5.2.3 F5.3.1 F5.3.2 F5.5.2 "
    "F2.3.2 F2.3.3 F2.5.1 F2.5.2 F2.5.3 F2.6.2 F2.6.3 F2.2.2 "
    "F1.6.1 F1.6.3 F3.4.2 F1.7.4 F4.5.1 F5.6.1 F5.6.2").split()
ADVANCED_SECURITY_DEFERRED = {"F2.3.2", "F2.3.3"}  # D-049
MVP_SET = (set(COMPLETED_AT_RECONCILIATION) | set(BUNDLES)) - ADVANCED_SECURITY_DEFERRED
DEFERRED = set((
    "F1.1.3 F1.2.2 F1.2.3 F1.2.4 F1.2.5 F1.3.1 F1.3.2 F1.3.3 F1.4.1 F1.4.2 F1.5.1 F1.5.2 F1.5.3 F1.6.2 "
    "F2.1.2 F2.2.1 F2.2.3 F2.2.4 F2.4.1 F2.4.2 F5.4.1").split())


def load():
    text = (ROADMAP / "roadmap-data.js").read_text(encoding="utf-8")
    data = json.loads(text[text.index("{", text.index("window.ROADMAP")):text.rindex("}") + 1])
    features = {}

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("id"), str) and FEATURE.match(node["id"]):
                features[node["id"]] = node
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(data)
    return features


def phase(fid):
    return int(FEATURE.match(fid).group(1))


def members(dep, features):
    if FEATURE.match(dep):
        return [dep]
    match = EPIC.match(dep)
    if not match:
        return []
    return [f for f in features if f.startswith("F%s.%s." % match.groups())]


def graph(features, ids):
    edges = {}
    for f in ids:
        deps = features[f].get("dep", [])
        epics = [d for d in deps if EPIC.match(d)]
        found = {m for d in deps for m in members(d, features)}
        if len(epics) == 2:  # the data stores a range "Ea–Eb" as its two end epics
            lo, hi = sorted(tuple(map(int, e[1:].split("."))) for e in epics)
            found |= {g for g in features if lo <= tuple(map(int, g[1:].split(".")[:2])) <= hi}
        edges[f] = sorted(found)
    return edges


def find_cycle(edges):
    state, path = {}, []

    def visit(node):
        state[node] = 1
        path.append(node)
        for nxt in edges.get(node, []):
            if nxt not in edges:
                continue
            if state.get(nxt) == 1:
                return path[path.index(nxt):] + [nxt]
            if nxt not in state:
                found = visit(nxt)
                if found:
                    return found
        path.pop()
        state[node] = 2
        return None

    for start in edges:
        if start not in state:
            found = visit(start)
            if found:
                return found
    return None


class RoadmapDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.features = load()
        cls.mvp = {f for f, v in cls.features.items() if v.get("mvp")}
        cls.done = {f for f, v in cls.features.items() if v["st"] == "done"}

    def test_total_and_mvp_set(self):
        self.assertEqual(len(self.features), 239)
        self.assertEqual(self.mvp, MVP_SET)
        self.assertEqual(len(MVP_SET), 62)
        self.assertFalse(self.mvp & (DEFERRED | ADVANCED_SECURITY_DEFERRED))
        self.assertEqual(len(DEFERRED), 21)
        self.assertTrue(DEFERRED <= set(self.features))

    def test_documented_counts_match_derived_counts(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location("roadmap_sync", ROOT / "tools" / "sync_roadmap_counts.py")
        sync = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sync)
        def read(name):
            return (ROADMAP / name).read_text(encoding="utf-8")
        expected = sync.synchronized(read)
        for name, content in expected.items():
            self.assertEqual(read(name), content, name)
        for name, old, new in (("PROGRESS.md", "| MVP progress | **52 / 62**", "| MVP progress | **51 / 62**"),
                               ("HANDOVER.md", "(52 completed, 10 remaining)", "(51 completed, 11 remaining)")):
            with self.subTest(surface=name):
                def drift(path):
                    return read(path).replace(old, new, 1) if path == name else read(path)
                self.assertNotEqual(drift(name), expected[name])
                self.assertEqual(expected, sync.synchronized(drift))
                self.assertIn("52 / 64", expected[name])

    def test_current_next_action_names_the_practical_mvp(self):
        text = (ROADMAP / "roadmap-data.js").read_text(encoding="utf-8")
        data = json.loads(text[text.index("{", text.index("window.ROADMAP")):text.rindex("}") + 1])
        for language in ("en", "ar"):
            self.assertIn(str(len(self.mvp)), data["current"]["next"][language])

    def test_current_state_does_not_claim_the_old_size(self):
        master = (ROADMAP / "MASTER_ROADMAP.md").read_text(encoding="utf-8")
        self.assertNotRegex(master, r"\b84 MVP\b")
        html = (ROADMAP / "roadmap.html").read_text(encoding="utf-8")
        self.assertNotRegex(html, r"\b84 MVP\b")

    def test_mvp_dependencies_are_mvp_or_completed(self):
        edges = graph(self.features, sorted(self.mvp))
        for feature, deps in edges.items():
            for dep in deps:
                self.assertTrue(dep in self.mvp or dep in self.done,
                                "%s depends on %s, which is neither MVP nor completed" % (feature, dep))

    def test_no_cycles_or_self_dependencies(self):
        edges = graph(self.features, sorted(self.features))
        for feature, deps in edges.items():
            self.assertNotIn(feature, deps, "%s depends on itself" % feature)
        self.assertIsNone(find_cycle(edges))

    def test_cycle_detection_finds_a_loop(self):
        self.assertEqual(find_cycle({"A": ["B"], "B": ["C"], "C": ["A"]}), ["A", "B", "C", "A"])
        self.assertIsNone(find_cycle({"A": ["B"], "B": []}))

    def test_documentation_precedes_the_validation_gate(self):
        edges = graph(self.features, sorted(self.mvp))
        self.assertIn("F1.6.3", edges["F5.6.2"])
        self.assertNotIn("F5.6.2", edges["F1.6.3"])

    def test_completed_mvp_features_stay_in_the_set(self):
        # A completed MVP feature never loses its flag; later completions need no change here.
        for feature in self.done & MVP_SET:
            self.assertIn(feature, self.mvp)


if __name__ == "__main__":
    unittest.main()
