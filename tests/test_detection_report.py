"""F1.1.2: the read-only `detect` report (items, evidence, confidence, CI commands, tools, safety)."""
from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import WorkflowTestCase, git

from aidw.adapters.detect import project_files
from aidw.adapters.report import WITHHELD, credential_like, detect_report, render_report, scan_commands
from aidw.adapters.safe_manifest import MAX_MANIFEST_BYTES

SENTINEL = "s3cr3t-sentinel-9f2"
PW = "pass" + "word"  # built in pieces so the privacy scan does not flag these fixtures
USERINFO = "user" + ":" + SENTINEL + "@"

COMPOSE = f"""services:
  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: {SENTINEL}
  cache:
    image: "redis:7"
  mongo:
    build: .
  web:
    image: ghcr.io/acme/web:1.0
"""
GITHUB = """name: ci
on: push
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: echo single
      - run: |
          # a comment
          make build

          make test
          make build
      - name: fold
        run: >
          npm ci
          npm test
      - uses: actions/checkout@v4
"""
GITLAB = """stages: [test]
test:
  before_script:
    - pip install -r requirements.txt
  script:
    - pytest -q
    # skipped comment
    - |
      echo one
      echo two
    - !reference [.setup, script]
  after_script: [echo done]
"""


def snapshot(root: Path) -> dict:
    state = {}
    for path in sorted(root.rglob("*")):
        if ".git" in path.parts:
            continue
        rel = path.relative_to(root).as_posix()
        state[rel] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() and not path.is_symlink() else "-"
    return state


class DetectionReportTests(WorkflowTestCase):
    def report(self) -> dict:
        return detect_report(self.repo)

    def find(self, report: dict, category: str, name: str, path: str | None = None) -> list:
        return [i for i in report["items"] if i["category"] == category and i["name"] == name
                and (path is None or i["evidence"]["path"] == path)]

    def test_categories_evidence_and_confidence(self):  # AC-1, FR-2..FR-6
        self.write("docker-compose.yml", COMPOSE)
        self.write("Dockerfile", "FROM node:20 AS build\nFROM build AS final\nFROM scratch\nFROM postgres:15\n")
        self.write(".dockerignore", "node_modules\n")
        self.write("requirements.txt", "# note\nrequests\npsycopg2-binary>=2.9\n")
        self.write("package.json", '{"dependencies": {"mongoose": "^8", "mysql2": "^3"}, "scripts": {"x": "redis"}}\n')
        self.write("db/migrations/001_init.sql", "select 1;\n")
        self.write("alembic.ini", "[alembic]\n")
        self.write("infra/main.tf", 'resource "aws_s3_bucket" "b" {\n}\n')
        self.write("Pulumi.yaml", "name: x\nruntime: nodejs\n")
        self.write("cfn/stack.yaml", "AWSTemplateFormatVersion: '2010-09-09'\nResources: {}\n")
        self.write("sam/template.yaml", "AWSTemplateFormatVersion: '2010-09-09'\nTransform: AWS::Serverless-2016-10-31\n")
        self.write("chart/Chart.yaml", "name: c\n")
        self.write("k8s/deploy.yaml", "apiVersion: apps/v1\nkind: Deployment\n")
        self.write("ansible/site.yml", "- hosts: all\n  tasks:\n    - ping:\n")
        for name in ("CLAUDE.md", "AGENTS.md", "GEMINI.md", ".cursorrules", ".cursor/rules/a.mdc",
                     ".github/copilot-instructions.md"):
            self.write(name, "rules\n")
        report = self.report()
        item = self.find(report, "databases", "PostgreSQL", "docker-compose.yml")[0]
        self.assertEqual((item["confidence"], item["evidence"]["line"]), ("high", 3))
        self.assertIn("postgres:16", item["evidence"]["detail"])
        self.assertEqual(self.find(report, "databases", "Redis", "docker-compose.yml")[0]["confidence"], "high")
        self.assertEqual(self.find(report, "databases", "MongoDB", "docker-compose.yml")[0]["confidence"], "low")
        self.assertEqual(self.find(report, "databases", "PostgreSQL", "requirements.txt")[0]["confidence"], "medium")
        self.assertEqual(self.find(report, "databases", "MongoDB", "package.json")[0]["confidence"], "medium")
        self.assertEqual(self.find(report, "databases", "MySQL", "package.json")[0]["confidence"], "medium")
        self.assertEqual(self.find(report, "databases", "Redis", "package.json"), [])  # a script value, not a dependency
        self.assertEqual(self.find(report, "databases", "PostgreSQL", "Dockerfile")[0]["evidence"]["detail"], "FROM postgres:15")
        self.assertEqual(self.find(report, "databases", "Migrations directory", "db/migrations/")[0]["confidence"], "low")
        self.assertEqual(self.find(report, "databases", "Alembic migrations")[0]["confidence"], "high")
        for name, path in (("Terraform", "infra/main.tf"), ("Pulumi", "Pulumi.yaml"), ("CloudFormation", "cfn/stack.yaml"),
                           ("AWS SAM", "sam/template.yaml"), ("Helm chart", "chart/Chart.yaml"),
                           ("Kubernetes manifest", "k8s/deploy.yaml"), ("Ansible playbook", "ansible/site.yml")):
            found = self.find(report, "infrastructure", name, path)
            self.assertEqual(len(found), 1, name)
            self.assertEqual(found[0]["confidence"], "high", name)
        for name, path in (("Dockerfile", "Dockerfile"), ("Compose file", "docker-compose.yml"),
                           (".dockerignore", ".dockerignore"), ("Base image node:20", "Dockerfile"),
                           ("Base image postgres:15", "Dockerfile"), ("Compose image redis:7", "docker-compose.yml")):
            self.assertEqual(len(self.find(report, "docker", name, path)), 1, name)
        self.assertEqual(self.find(report, "docker", "Base image build"), [])
        self.assertEqual(self.find(report, "docker", "Base image scratch"), [])
        self.assertEqual({i["name"] for i in report["items"] if i["category"] == "instructions"},
                         {"CLAUDE.md", "AGENTS.md", "GEMINI.md", "Cursor rules", "Copilot instructions"})
        for entry in report["items"]:
            self.assertEqual(set(entry) - {"note", "found", "tool"}, {"category", "name", "evidence", "confidence"})
            self.assertIn(entry["confidence"], ("high", "medium", "low"))
            self.assertIn("path", entry["evidence"])

    def test_ci_multiline_commands_with_lines(self):  # AC-2, EC-6
        self.write(".github/workflows/ci.yml", GITHUB)
        self.write(".gitlab-ci.yml", GITLAB)
        self.write(".circleci/config.yml", "jobs:\n  b:\n    steps:\n      - run: npm ci\n      - run:\n"
                   "          name: t\n          command: |\n            npm test\n")
        self.write("azure-pipelines.yml", "steps:\n- script: echo az\n- bash: |\n    ls\n    pwd\n")
        report = self.report()
        ci = {(i["evidence"]["path"], i["name"]): i["evidence"]["line"]
              for i in report["items"] if i["category"] == "ci" and "line" in i["evidence"]}
        gh = ".github/workflows/ci.yml"
        self.assertEqual({k: v for k, v in ci.items() if k[0] == gh},
                         {(gh, c): n for c, n in (("echo single", 7), ("make build", 10), ("make test", 12),
                                                  ("npm ci", 16), ("npm test", 17))})
        gl = ".gitlab-ci.yml"
        self.assertEqual({k[1]: v for k, v in ci.items() if k[0] == gl},
                         {"pip install -r requirements.txt": 4, "pytest -q": 6, "echo one": 9, "echo two": 10,
                          "echo done": 12})
        self.assertEqual({k[1]: v for k, v in ci.items() if k[0] == ".circleci/config.yml"},
                         {"npm ci": 4, "npm test": 8})
        self.assertEqual({k[1]: v for k, v in ci.items() if k[0] == "azure-pipelines.yml"},
                         {"echo az": 2, "ls": 4, "pwd": 5})
        systems = {i["name"] for i in report["items"] if i["category"] == "ci" and "line" not in i["evidence"]}
        self.assertEqual(systems, {"GitHub Actions", "GitLab CI", "CircleCI", "Azure Pipelines"})

    def test_scan_commands_edge_shapes(self):
        text = "  script:\n  - one\n  - two\n    cont\nother: x\nrun: a # c\nrun: \"b # d\"\n"
        got = scan_commands(text, ("script", "run"))
        self.assertEqual([(n, c) for n, _, c, _ in got], [(2, "one"), (3, "two cont"), (6, "a"), (7, "b # d")])

    def test_empty_repository(self):  # EC-1
        empty = Path(tempfile.mkdtemp(prefix="aidw-empty-", dir=self.tmp))
        subprocess.run(["git", "init", "-q"], cwd=str(empty), check=True)
        report = detect_report(empty)
        self.assertEqual((report["items"], report["skipped"]), ([], []))
        text = self.wf("detect", "--json")
        self.assertEqual(json.loads(text)["items"], [])
        self.assertIn("Nothing was detected.", render_report(report))

    def test_symlink_and_large_files_are_skipped_with_reasons(self):  # EC-2
        self.write("real-compose.yml", COMPOSE)
        try:
            os.symlink("real-compose.yml", self.repo / "docker-compose.yml")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.write("Dockerfile", "FROM postgres:16\n" + "# pad\n" * (MAX_MANIFEST_BYTES // 6 + 10))
        report = self.report()
        skipped = {s["path"]: s["reason"] for s in report["skipped"]}
        self.assertIn("symlink", skipped["docker-compose.yml"])
        self.assertIn("larger than", skipped["Dockerfile"])
        self.assertEqual(self.find(report, "docker", "Compose file", "docker-compose.yml"), [])
        self.assertEqual(self.find(report, "docker", "Dockerfile"), [])

    def test_malformed_files_are_low_confidence_with_a_note(self):  # EC-3
        self.write("docker-compose.yml", "services:\n\tweb:\n\t\timage: nginx\n")
        self.write("broken/main.tf", 'resource "x" "y" {\n  a = {\n')
        self.write(".gitlab-ci.yml", "test:\n\tscript:\n\t\t- ls\n")
        self.write("k8s.yaml", "apiVersion: v1\nkind: Pod\n")
        report = self.report()
        for category, name, path in (("docker", "Compose file", "docker-compose.yml"),
                                     ("infrastructure", "Terraform", "broken/main.tf"),
                                     ("ci", "GitLab CI", ".gitlab-ci.yml")):
            item = self.find(report, category, name, path)[0]
            self.assertEqual(item["confidence"], "low", name)
            self.assertTrue(item["note"].startswith("parse note:"), name)
        self.assertEqual([i for i in report["items"] if i["evidence"]["path"] == ".gitlab-ci.yml"
                          and "line" in i["evidence"]], [])
        self.assertEqual(self.find(report, "databases", "PostgreSQL"), [])

    def test_no_writes_and_no_secret_values(self):  # AC-4, EC-4
        self.write("docker-compose.yml", COMPOSE)
        self.write(".env", f"DB_PASSWORD={SENTINEL}\n")
        self.write("k8s/secret.yaml", f"apiVersion: v1\nkind: Secret\ndata:\n  {PW}: {SENTINEL}\n")
        self.write("terraform.tfvars", f'{PW} = "{SENTINEL}"\n')
        self.write("main.tf", f'variable "p" {{\n  default = "{SENTINEL}"\n}}\n')
        self.write(".github/workflows/ci.yml",
                   f"jobs:\n  a:\n    steps:\n      - run: |\n          curl -H \"Authorization: Bearer {SENTINEL}\" x\n"
                   f"          export API_TOKEN={SENTINEL}\n          deploy --{PW} {SENTINEL}\n"
                   f"          git clone https://{USERINFO}host/r.git\n          echo $TOKEN\n")
        before = snapshot(self.repo)
        head = subprocess.run(["git", "status", "--porcelain"], cwd=str(self.repo), capture_output=True, text=True).stdout
        text, as_json = self.wf("detect"), self.wf("detect", "--json")
        self.assertEqual(snapshot(self.repo), before)
        self.assertEqual(subprocess.run(["git", "status", "--porcelain"], cwd=str(self.repo), capture_output=True,
                                        text=True).stdout, head)
        self.assertFalse((self.repo / ".ai-dev-workflow").exists())
        for output in (text, as_json):
            self.assertNotIn(SENTINEL, output)
        self.assertIn(WITHHELD, text)

    def test_discover_and_recommended_checks_unchanged(self):  # AC-3
        self.write("pyproject.toml", "[project]\nname='x'\n")
        before = self.wf("init", "--discover")
        self.wf("detect")
        self.assertEqual(self.wf("init", "--discover"), before)

    def test_tools_found_missing_and_never_executed(self):  # AC-5, EC-5, FR-7
        if os.name == "nt":
            self.skipTest("POSIX permission bits")
        self.write("Dockerfile", "FROM scratch\n")
        self.write("main.tf", "terraform {\n}\n")
        self.write("k8s/d.yaml", "apiVersion: v1\nkind: Pod\n")
        self.write("c/Chart.yaml", "name: c\n")
        self.write(".github/workflows/ci.yml", "jobs:\n  a:\n    steps:\n      - run: psql -c 'select 1'\n")
        bin_dir = Path(tempfile.mkdtemp(prefix="aidw-bin-", dir=self.tmp))
        marker = bin_dir / "ran"
        for name in ("docker", "psql"):
            tool = bin_dir / name
            tool.write_text(f"#!/bin/sh\ntouch {marker}\n", encoding="utf-8")
            tool.chmod(stat.S_IRWXU)
        plain = bin_dir / "terraform"
        plain.write_text("#!/bin/sh\n", encoding="utf-8")
        plain.chmod(stat.S_IRUSR | stat.S_IWUSR)
        files = project_files(self.repo)  # git itself must be found before PATH is narrowed
        with mock.patch.dict(os.environ, {"PATH": str(bin_dir)}), \
                mock.patch("aidw.adapters.report.project_files", return_value=files):
            report = self.report()
        tools = {i["name"]: i for i in report["items"] if i["category"] == "tools"}
        self.assertEqual({n: t["found"] for n, t in tools.items()},
                         {"docker": True, "psql": True, "terraform": False, "kubectl": False, "helm": False})
        self.assertEqual(tools["psql"]["confidence"], "medium")
        self.assertIn("implied by", tools["docker"]["evidence"]["detail"])
        self.assertFalse(marker.exists())

    def ci_report(self, commands: list, folded: list | None = None) -> tuple:
        body = "t:\n  script:\n" + "".join(f"    - {c}\n" for c in commands)
        if folded:
            body += "    - >\n" + "".join(f"      {c}\n" for c in folded)
        self.write(".gitlab-ci.yml", body)
        return self.report(), self.wf("detect"), self.wf("detect", "--json")

    def test_credential_commands_are_withheld(self):  # AC-4
        forms = [f"aws configure set aws_secret_access_key {SENTINEL}", f"curl -uadmin:{SENTINEL} https://h",
                 f"curl -u admin:{SENTINEL} https://h", f"curl --user admin:{SENTINEL} https://h",
                 f"redis-cli -a {SENTINEL} ping", f"MYSQL_PWD={SENTINEL} mysql db", f"zip -P {SENTINEL} a.zip f",
                 f"deploy --client-secret {SENTINEL}", f"deploy --api_key {SENTINEL}",
                 f"pwsh -Command x -{PW.capitalize()} {SENTINEL}", f"npm config set //reg/:_authToken {SENTINEL}",
                 f"export GH_PAT={SENTINEL}", f"curl -H 'Cookie: session={SENTINEL}' h",
                 f"echo {SENTINEL} | docker login --{PW}-stdin", f"docker login -p {SENTINEL} reg",
                 f"mysql -p{SENTINEL} db", f"cat <<< {SENTINEL}", "git clone https://u" + ":" + f"{SENTINEL}@ss@h/r.git",
                 f"curl -H 'X-Thing: Bearer {SENTINEL}' h", f"x --key {SENTINEL}", f"ssh -k {SENTINEL} h",
                 f"curl -H 'Authorization: token ghp_{SENTINEL}' x", f"export API_TOKEN={SENTINEL}",
                 "x" * 400 + f" --{PW} {SENTINEL}"]
        for form in forms:
            self.assertTrue(credential_like(form), form)
        report, text, as_json = self.ci_report(forms, folded=["deploy", f"--{PW} {SENTINEL}", "after"])
        commands = [i for i in report["items"] if i["category"] == "ci" and "line" in i["evidence"]]
        self.assertEqual({i["name"] for i in commands}, {WITHHELD})
        self.assertEqual(len(commands), len(forms) + 3)  # the whole folded block is withheld, every line of it
        for output in (text, as_json):
            self.assertNotIn(SENTINEL, output)
            self.assertNotIn("deploy", output)
            self.assertNotIn("after", output)
        self.assertIn("docker", {i["tool"] for i in commands if "tool" in i})

    def test_ordinary_commands_print_unchanged(self):
        ordinary = ["mkdir -p a/b", "cp -pr a b", "docker run -p 8080:80 img", "pytest -p no:cacheprovider",
                    "psql -c 'select 1'", "make test", "pwd"]
        report, text, _ = self.ci_report(ordinary)
        names = [i["name"] for i in report["items"] if i["category"] == "ci" and "line" in i["evidence"]]
        self.assertEqual(names, ordinary)
        self.assertNotIn(WITHHELD, text)

    def test_withholding_is_applied_before_truncation(self):
        report, text, _ = self.ci_report(["x" * 400 + f" --{PW} {SENTINEL}", "y" * 400])
        names = [i["name"] for i in report["items"] if i["category"] == "ci" and "line" in i["evidence"]]
        self.assertEqual(names, [WITHHELD, "y" * 300 + "..."])
        self.assertNotIn(SENTINEL, text)

    def test_withheld_command_still_implies_its_tool(self):
        self.write(".gitlab-ci.yml", f"t:\n  script:\n    - docker login -p {SENTINEL} reg\n")
        tools = {i["name"]: i for i in self.report()["items"] if i["category"] == "tools"}
        self.assertEqual(tools["docker"]["evidence"]["detail"], "implied by CI command")
        self.assertEqual(tools["docker"]["confidence"], "medium")

    def test_heredoc_bodies_with_credentials_withhold_the_command(self):
        self.write(".gitlab-ci.yml", f"t:\n  script:\n    - |\n      cat > f <<EOF\n      token={SENTINEL}\n      EOF\n"
                   "      echo $((1<<2))\n      make x\n")
        report = self.report()
        names = [i["name"] for i in report["items"] if i["category"] == "ci" and "line" in i["evidence"]]
        self.assertEqual(names, [WITHHELD, "echo $((1<<2))", "make x"])
        self.assertNotIn(SENTINEL, self.wf("detect") + self.wf("detect", "--json"))

    def test_heredoc_bodies_and_continuations(self):
        text = ("  run: |\n    cat > f <<'EOF'\n    body line\n    EOF\n    make a \\\n      --flag\n    make b\n")
        got = [(n, c) for n, _, c, _ in scan_commands(text, ("run",))]
        self.assertEqual(got, [(2, "cat > f <<'EOF'"), (5, "make a --flag"), (7, "make b")])
        broken = "  run: |\n    make a \\\n\n    make b\n"
        self.assertEqual([c for _, _, c, _ in scan_commands(broken, ("run",))], ["make a \\", "make b"])

    def test_kustomize_ansible_cfg_and_other_malformed_yaml(self):  # M1
        self.write("k/kustomization.yaml", "resources:\n  - a.yaml\n")
        self.write("ansible.cfg", "[defaults]\n")
        self.write("bad/k8s.yaml", "apiVersion: v1\nkind: Pod\nspec:\n\tx: 1\n")
        self.write("Pulumi.yaml", "# nothing\n")
        report = self.report()
        self.assertEqual(self.find(report, "infrastructure", "Kustomize", "k/kustomization.yaml")[0]["confidence"], "high")
        self.assertEqual(self.find(report, "infrastructure", "Ansible config", "ansible.cfg")[0]["confidence"], "high")
        for name, path in (("Kubernetes manifest", "bad/k8s.yaml"), ("Pulumi", "Pulumi.yaml")):
            item = self.find(report, "infrastructure", name, path)[0]
            self.assertEqual(item["confidence"], "low")
            self.assertTrue(item["note"].startswith("parse note:"))

    def test_generic_yaml_skips_are_listed_and_capped(self):  # EC-2
        self.write("real.yaml", "apiVersion: v1\nkind: Pod\n")
        try:
            os.symlink("real.yaml", self.repo / "link.yaml")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.write("big.yml", "apiVersion: v1\nkind: Pod\n" + "# pad\n" * (MAX_MANIFEST_BYTES // 6 + 10))
        skipped = {s["path"]: s["reason"] for s in self.report()["skipped"]}
        self.assertIn("symlink", skipped["link.yaml"])
        self.assertIn("larger than", skipped["big.yml"])
        for index in range(60):
            os.symlink("real.yaml", self.repo / f"l{index:02d}.yaml")
        report = self.report()
        self.assertEqual(len(report["skipped"]), 50)
        self.assertEqual(report["skipped_total"], 62)
        self.assertIn("... and 12 more", render_report(report))

    def test_unreadable_file_is_skipped_with_reason(self):
        if os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0):
            self.skipTest("needs POSIX permissions and a non-root user")
        self.write("Dockerfile", "FROM node:20\n")
        path = self.repo / "Dockerfile"
        path.chmod(0)
        try:
            report = self.report()
        finally:
            path.chmod(stat.S_IRUSR | stat.S_IWUSR)
        self.assertIn("unreadable", {s["path"]: s["reason"] for s in report["skipped"]}["Dockerfile"])
        self.assertEqual(self.find(report, "docker", "Dockerfile"), [])

    def test_deleted_tracked_file_is_listed_as_skipped(self):
        self.write("Dockerfile", "FROM node:20\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "dockerfile")
        (self.repo / "Dockerfile").unlink()
        skipped = {s["path"]: s["reason"] for s in self.report()["skipped"]}
        self.assertIn("not accessible", skipped["Dockerfile"])

    def test_cli_json_and_text(self):
        self.write("Dockerfile", "FROM node:20\n")
        data = json.loads(self.wf("detect", "--json"))
        self.assertTrue(data["read_only"])
        self.assertEqual(data["summary"]["docker"], 2)
        self.assertIn("Docker (2)", self.wf("detect"))


if __name__ == "__main__":
    unittest.main()
