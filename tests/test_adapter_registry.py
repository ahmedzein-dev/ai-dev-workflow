"""Declarative adapter format, bounded evaluator and setup nonactivation."""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import List, Optional
from unittest import mock

from helpers import WorkflowTestCase, git

from aidw.adapters.registry import (AdapterError, MAX_EVIDENCE, MAX_INVENTORY, evaluate_adapter,
                                    load_registry, validate_adapter)


SCHEMA = (Path(__file__).resolve().parents[1] / "skills" / "ai-dev-workflow" / "scripts" / "aidw" /
          "adapters" / "schema" / "adapter-v1.schema.json")


def adapter(*conditions: dict, **metadata: object) -> dict:
    return {"schema_version": 1, "id": "example", "name": "Example", "detect": list(conditions), **metadata}


class AdapterFormatTest(unittest.TestCase):
    def test_schema_and_runtime_required_fields_and_five_operators(self) -> None:
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        self.assertEqual(set(schema["required"]), {"schema_version", "id", "name", "detect"})
        self.assertFalse(schema["additionalProperties"])
        choices = schema["properties"]["detect"]["items"]["oneOf"]
        operators = {next(iter(choice["properties"])) for choice in choices}
        self.assertEqual(operators, {"file", "glob", "contains", "json_has", "toml_has"})
        self.assertIsNone(re.search(schema["properties"]["name"]["pattern"], "   "))
        file_rule = next(choice["properties"]["file"] for choice in choices if "file" in choice["properties"])
        for invalid in ("/absolute", "a/../outside", "a\\outside", "line\nbreak",
                        ".", "foo/", "foo/./bar", "line\u2028break"):
            with self.subTest(invalid=invalid):
                self.assertIsNone(re.search(file_rule["pattern"], invalid))
                with self.assertRaises(AdapterError):
                    validate_adapter(adapter({"file": invalid}))
        examples = [{"file": "a.txt"}, {"glob": "src/*.py"},
                    {"contains": {"path": "a.txt", "literal": "hello"}},
                    {"json_has": {"path": "a.json", "key": "a.b"}},
                    {"toml_has": {"path": "a.toml", "key": "a.b"}}]
        for entry in examples:
            with self.subTest(entry=entry):
                self.assertEqual(len(validate_adapter(adapter(entry)).detect), 1)
        for document in (adapter({"unknown": "a.txt"}), adapter({"file": "a", "glob": "*"}),
                         adapter({"file": "../outside"}), adapter({"glob": "[a]"}),
                         adapter({"json_has": {"path": "a.json", "key": "a.0"}}),
                         {"schema_version": 2, "id": "example", "name": "Example", "detect": examples[:1]},
                         {"schema_version": 1, "id": "example", "name": "Example", "detect": []}):
            with self.subTest(document=document), self.assertRaises(AdapterError):
                validate_adapter(document)

    def test_bundled_loading_is_sorted_frozen_and_all_or_nothing(self) -> None:
        bundled = load_registry()
        self.assertEqual([item.id for item in bundled], ["synthetic-example"])
        self.assertEqual(load_registry(), bundled)
        with self.assertRaises(AttributeError):
            bundled[0].id = "changed"  # type: ignore[misc]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "b.json").write_text(json.dumps(adapter({"file": "b"})), encoding="utf-8")
            (root / "a.json").write_text(json.dumps(adapter({"file": "a"})), encoding="utf-8")
            with self.assertRaisesRegex(AdapterError, "duplicate bundled adapter ID"):
                load_registry(root)
            (root / "b.json").write_text("{invalid", encoding="utf-8")
            with self.assertRaisesRegex(AdapterError, "JSON cannot be read"):
                load_registry(root)
            (root / "b.json").write_text(json.dumps(adapter({"file": "b"}, id="second")), encoding="utf-8")
            self.assertEqual([item.id for item in load_registry(root)], ["example", "second"])

    def test_command_metadata_is_inert(self) -> None:
        item = validate_adapter(adapter({"file": "marker"}, confidence="high",
                                        checks=[{"id": "poison", "name": "Never run", "command": "exit 99"}]))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            git(root, "init")
            (root / "marker").write_text("marker", encoding="utf-8")
            with mock.patch("os.system", side_effect=AssertionError("must not execute")):
                result = evaluate_adapter(item, root, ["marker"])
        self.assertEqual(result.status, "match")
        self.assertEqual(result.evidence, ("marker",))
        self.assertEqual(result.declared_confidence, "high")
        self.assertEqual(item.checks[0].command, "exit 99")


class AdapterEvaluationTest(WorkflowTestCase):
    def evaluate(self, *conditions: dict, files: Optional[List[str]] = None, component_root: str = "."):
        item = validate_adapter(adapter(*conditions))
        return evaluate_adapter(item, self.repo, files or [], component_root)

    def test_all_five_operators_and_component_relative_evidence(self) -> None:
        self.write("pkg/marker", "hello world")
        self.write("pkg/src/app.py", "print('ok')")
        self.write("pkg/data.json", '{"outer":{"inner":false}}')
        self.write("pkg/data.toml", "[tool.demo]\nenabled = true # comment\n")
        files = ["pkg/marker", "pkg/src/app.py", "pkg/data.json", "pkg/data.toml"]
        result = self.evaluate({"file": "marker"}, {"glob": "src/*.py"},
                               {"contains": {"path": "marker", "literal": "world"}},
                               {"json_has": {"path": "data.json", "key": "outer.inner"}},
                               {"toml_has": {"path": "data.toml", "key": "tool.demo.enabled"}},
                               files=files, component_root="pkg")
        self.assertEqual(result.status, "match")
        self.assertEqual(result.evidence, tuple(sorted(files)))

    def test_missing_nonobject_and_malformed_inputs_are_distinct(self) -> None:
        self.write("data.json", '{"a":1}')
        self.assertEqual(self.evaluate({"file": "missing"}, files=["data.json"]).status, "nonmatch")
        self.assertEqual(self.evaluate({"json_has": {"path": "data.json", "key": "a.b"}},
                                       files=["data.json"]).status, "nonmatch")
        self.write("data.json", "{bad")
        self.assertEqual(self.evaluate({"json_has": {"path": "data.json", "key": "a"}},
                                       files=["data.json"]).status, "error")
        self.write("data.toml", '[tool."quoted"]\nvalue = 1\n')
        result = self.evaluate({"toml_has": {"path": "data.toml", "key": "tool.value"}},
                               files=["data.toml"])
        self.assertEqual((result.status, result.reason), ("error", "unsupported TOML syntax"))

    def test_toml_comments_and_quoted_values_do_not_invent_keys(self) -> None:
        self.write("data.toml", "# phantom = true\n[tool.demo]\nnote = '# phantom = true'\n"
                                "items = [1, true, 'x']\nenabled = true\n")
        files = ["data.toml"]
        self.assertEqual(self.evaluate({"toml_has": {"path": "data.toml", "key": "tool.demo.enabled"}},
                                       files=files).status, "match")
        self.assertEqual(self.evaluate({"toml_has": {"path": "data.toml", "key": "tool.demo.phantom"}},
                                       files=files).status, "nonmatch")
        self.write("data.toml", "[tool.demo]\nenabled = true\nenabled = false\n")
        self.assertEqual(self.evaluate({"toml_has": {"path": "data.toml", "key": "tool.demo.enabled"}},
                                       files=files).status, "error")
        self.write("data.toml", "enabled = 01\n")
        self.assertEqual(self.evaluate({"toml_has": {"path": "data.toml", "key": "enabled"}},
                                       files=files).status, "error")
        self.write("data.toml", "[tool]\nitems = [1,,2]\n")
        self.assertEqual(self.evaluate({"toml_has": {"path": "data.toml", "key": "tool.items"}},
                                       files=files).status, "error")

    def test_invalid_utf8_is_an_evaluation_error(self) -> None:
        (self.repo / "data.json").write_bytes(b'{"a":true}\xff')
        result = self.evaluate({"json_has": {"path": "data.json", "key": "a"}}, files=["data.json"])
        self.assertEqual(result.status, "error")

    def test_tracked_file_removed_from_disk_is_nonmatch(self) -> None:
        self.write("deleted.txt", "old")
        git(self.repo, "add", "deleted.txt")
        (self.repo / "deleted.txt").unlink()
        self.assertEqual(self.evaluate({"file": "deleted.txt"}, files=["deleted.txt"]).status, "nonmatch")
        self.assertEqual(self.evaluate({"glob": "*.txt"}, files=["deleted.txt"]).status, "nonmatch")

    def test_later_error_is_not_hidden_by_earlier_nonmatch(self) -> None:
        self.write("bad.json", "{bad")
        result = self.evaluate({"file": "missing"}, {"json_has": {"path": "bad.json", "key": "a"}},
                               files=["bad.json"])
        self.assertEqual(result.status, "error")

    def test_inventory_and_glob_limits_are_errors(self) -> None:
        self.assertEqual(self.evaluate({"file": "x"}, files=[f"p{x}" for x in range(MAX_INVENTORY + 1)]).status,
                         "error")
        files = []
        for number in range(MAX_EVIDENCE + 1):
            rel = f"files/{number}.txt"
            self.write(rel, "ok")
            files.append(rel)
        self.assertEqual(self.evaluate({"glob": "files/*.txt"}, files=files).status, "error")

    def test_outside_ignored_and_oversized_are_not_matches(self) -> None:
        self.write("ignored.txt", "present")
        self.assertEqual(self.evaluate({"file": "ignored.txt"}, files=[]).status, "nonmatch")
        self.write(".gitignore", "ignored.txt\n")
        self.assertEqual(self.evaluate({"contains": {"path": "ignored.txt", "literal": "present"}},
                                       files=["ignored.txt"]).status, "error")
        self.assertEqual(self.evaluate({"contains": {"path": ".git/config", "literal": "core"}},
                                       files=[".git/config"]).status, "error")
        with self.assertRaises(AdapterError):
            validate_adapter(adapter({"file": "../outside"}))
        self.write("large.txt", "x" * (256 * 1024 + 1))
        self.assertEqual(self.evaluate({"contains": {"path": "large.txt", "literal": "x"}},
                                       files=["large.txt"]).status, "error")
        self.assertEqual(self.evaluate({"file": "large.txt"}, files=["large.txt"]).status, "match")
        self.assertEqual(self.evaluate({"glob": "large.*"}, files=["large.txt"]).status, "match")
        (self.repo / "binary.bin").write_bytes(b"\xff\xfe\x00")
        self.assertEqual(self.evaluate({"file": "binary.bin"}, files=["binary.bin"]).status, "match")

    def test_symlink_does_not_match_or_leak_external_contents(self) -> None:
        outside = self.home / "outside.txt"
        outside.write_text("SECRET_MARKER", encoding="utf-8")
        target = self.repo / "link.txt"
        try:
            target.symlink_to(outside)
        except OSError as exc:
            self.skipTest(f"symlink unavailable: {exc.__class__.__name__}")
        result = self.evaluate({"contains": {"path": "link.txt", "literal": "SECRET_MARKER"}},
                               files=["link.txt"])
        self.assertEqual(result.status, "error")
        self.assertNotIn("SECRET_MARKER", result.reason)

    def test_current_setup_output_is_unchanged(self) -> None:
        self.write("pubspec.yaml", "name: app\ndependencies:\n  flutter:\n    sdk: flutter\n")
        before = self.wf("init", "--discover", "--json")
        load_registry()
        self.assertEqual(self.wf("init", "--discover", "--json"), before)


if __name__ == "__main__":
    unittest.main()
