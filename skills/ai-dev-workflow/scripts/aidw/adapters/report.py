"""Read-only detection report: what a repository contains beyond languages and package managers (F1.1.2).

Every item carries its category, name, evidence (path, the matched key or line) and a confidence: high for an
explicit file or key, medium for an inference from a dependency or command, low for a name match only. Files are
read only through the safe manifest reader, never followed through symlinks, and only keys, names and commands are
reported; configuration values (environment, secrets) are never copied. Nothing is written or executed.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Set, Tuple

from aidw.adapters.detect import project_files
from aidw.adapters.safe_manifest import MAX_MANIFEST_BYTES, read_manifest

CATEGORIES = ("databases", "infrastructure", "docker", "ci", "instructions", "tools")
CATEGORY_TITLES = {"databases": "Databases", "infrastructure": "Infrastructure as code", "docker": "Docker",
                   "ci": "CI", "instructions": "Instruction files", "tools": "Tools on PATH"}
RANK = {"low": 0, "medium": 1, "high": 2}
MAX_COMMAND_CHARS = 300
MAX_LISTED_SKIPS = 50

DB_DEPENDENCIES = {
    "PostgreSQL": ("pg", "postgres", "postgresql", "psycopg", "psycopg2", "psycopg2-binary", "asyncpg", "pg-promise",
                   "tokio-postgres", "lib/pq", "jackc/pgx", "pgx", "postgres_ffi", "pg_query", "postgrex"),
    "MySQL": ("mysql", "mysql2", "mysqlclient", "pymysql", "mysql-connector-python", "mysql-connector-java",
              "mysql-connector-j", "go-sql-driver/mysql", "mysql_async", "mysql1", "mysql_client"),
    "Redis": ("redis", "ioredis", "go-redis", "redis/go-redis", "jedis", "lettuce-core", "predis/predis", "redis-py",
              "spring-boot-starter-data-redis", "redis_pool", "aioredis"),
    "MongoDB": ("mongodb", "mongoose", "pymongo", "motor", "mongo-driver", "mongodb/mongo-go-driver", "mongoid",
                "mongo", "mongo_dart", "mongodb-driver-sync", "spring-boot-starter-data-mongodb"),
    "SQLite": ("sqlite3", "better-sqlite3", "sqlite", "aiosqlite", "sqflite", "sqflite_common_ffi", "sqlite3_flutter_libs",
               "mattn/go-sqlite3", "rusqlite", "sqlite-jdbc"),
}
DB_IMAGES = {"postgres": "PostgreSQL", "postgresql": "PostgreSQL", "postgis": "PostgreSQL", "mysql": "MySQL",
             "mariadb": "MySQL", "redis": "Redis", "redis-stack": "Redis", "mongo": "MongoDB", "mongodb": "MongoDB"}
DB_SERVICE_NAMES = {"postgres": "PostgreSQL", "postgresql": "PostgreSQL", "mysql": "MySQL", "mariadb": "MySQL",
                    "redis": "Redis", "mongo": "MongoDB", "mongodb": "MongoDB"}
DEPENDENCY_FILES = ("package.json", "pyproject.toml", "pipfile", "pubspec.yaml", "go.mod", "cargo.toml", "gemfile",
                    "composer.json", "pom.xml", "build.gradle", "build.gradle.kts", "setup.py", "setup.cfg")
MIGRATION_DIRS = ("migrations", "migrate", "migration", "alembic")
K8S_KINDS_SKIP = {"Kustomization"}

CI_FILES = (
    ("GitHub Actions", re.compile(r"^\.github/workflows/[^/]+\.ya?ml$"), ("run",)),
    ("GitLab CI", re.compile(r"^\.gitlab-ci\.ya?ml$"), ("script", "before_script", "after_script")),
    ("CircleCI", re.compile(r"^\.circleci/config\.ya?ml$"), ("run", "command")),
    ("Azure Pipelines", re.compile(r"^(?:\.azure-pipelines/[^/]+|azure-pipelines[^/]*)\.ya?ml$"),
     ("script", "bash", "powershell", "pwsh")),
)
INSTRUCTION_FILES = {"claude.md": "CLAUDE.md", "agents.md": "AGENTS.md", "gemini.md": "GEMINI.md"}
CI_TOOL_WORDS = {"docker": "docker", "docker-compose": "docker", "terraform": "terraform", "kubectl": "kubectl",
                 "helm": "helm", "psql": "psql", "pulumi": "pulumi", "ansible-playbook": "ansible-playbook",
                 "aws": "aws", "sam": "sam", "mysql": "mysql", "redis-cli": "redis-cli", "mongosh": "mongosh",
                 "sqlite3": "sqlite3"}
ITEM_TOOLS = {("databases", "PostgreSQL"): "psql", ("databases", "MySQL"): "mysql", ("databases", "Redis"): "redis-cli",
              ("databases", "MongoDB"): "mongosh", ("databases", "SQLite"): "sqlite3",
              ("infrastructure", "Terraform"): "terraform", ("infrastructure", "Pulumi"): "pulumi",
              ("infrastructure", "CloudFormation"): "aws", ("infrastructure", "AWS SAM"): "sam",
              ("infrastructure", "Helm chart"): "helm", ("infrastructure", "Kubernetes manifest"): "kubectl",
              ("infrastructure", "Kustomize"): "kubectl", ("infrastructure", "Ansible playbook"): "ansible-playbook",
              ("infrastructure", "Ansible config"): "ansible-playbook"}

WITHHELD = "[command withheld]"
PATH_WITHHELD = "[path withheld]"
# Deny layer on top of the allowlist: any command containing one of these is never printed.
CREDENTIAL_WORDS = re.compile(
    r"(?i)secret|token|passw|(?<=[_-])pwd|pwd(?=[_=:-])|credential|auth|api[-_]?key|private[-_]?key|cookie|bearer|login|session"
    r"|--key\b|<<<|\w*_pat\s*=|\bpat\s*=|\w*key\s*=")
URL_USERINFO = re.compile(r"://[^/\s]*@")
USER_FLAG = re.compile(r"(?<![\w-])(?:-u\s*|--user[=\s]\s*)[^\s]*:")
CREDENTIAL_TOOLS = {"redis-cli", "zip", "unzip", "7z", "mysql", "mysqldump", "mariadb", "psql", "ssh", "sshpass", "scp",
                    "sftp", "openssl", "gpg"}
TOOL_SECRET_FLAG = re.compile(r"(?<!\S)-(?:a|P|p|k|K|e|pass|passin|passout)\S*")
URL_USERINFO_MASK = re.compile(r"(?<=://)[^/\s]*@")
BARE_USERINFO = re.compile(r"(?<![\w.@-])[^\s/@:\"']+:[^\s/]*@(?=[\w.-]+(?:[/:\s]|$))")
BLOCK_SCALAR = re.compile(r"^[|>][+\-0-9]*\s*(?:#.*)?$")
KEY_LINE = re.compile(r"^(\s*)((?:-\s+)*)([A-Za-z_][\w-]*)\s*:(?:\s+(.*?))?\s*$")


def credential_like(text: str) -> bool:
    """True when a command (or a joined block of lines) may carry a credential; such text is never printed."""
    if CREDENTIAL_WORDS.search(text) or URL_USERINFO.search(text) or USER_FLAG.search(text):
        return True
    words = text.split()
    while words and (re.match(r"^[A-Za-z_]\w*=", words[0]) or words[0] in ("sudo", "exec", "time", "env")):
        words.pop(0)
    return bool(words) and os.path.basename(words[0]) in CREDENTIAL_TOOLS and bool(TOOL_SECRET_FLAG.search(text))


SAFE_TOOLS = ("npm", "yarn", "pnpm", "pip", "pipx", "uv", "poetry", "python", "python3", "pytest", "tox", "go", "cargo",
              "make", "cmake", "mvn", "mvnw", "./mvnw", "gradle", "gradlew", "./gradlew", "dotnet", "flutter", "dart",
              "bundle", "rake", "composer", "php", "ruff", "mypy", "eslint", "prettier", "black", "terraform", "docker",
              "kubectl", "helm", "git")
SAFE_SUBCOMMANDS: Dict[str, Set[Tuple[str, ...]]] = {"terraform": {("fmt",), ("validate",), ("plan",), ("init",)},
                    "docker": {("build",), ("compose", "config"), ("compose", "build")},
                    "kubectl": {("apply",), ("get",), ("diff",)}, "helm": {("lint",), ("template",)},
                    "git": {("status",), ("diff",), ("log",)},
                    "python": {("-m", "pytest"), ("-m", "unittest"), ("-m", "ruff"), ("-m", "mypy")},
                    "python3": {("-m", "pytest"), ("-m", "unittest"), ("-m", "ruff"), ("-m", "mypy")}}
DENIED_WORDS = {"login", "logout", "auth", "config", "secret", "secrets", "exec", "publish", "adduser", "token",
                "tokens", "credentials", "credential", "-e", "--env", "--env-file"}
# Closed vocabulary: a token is printed only if it is on one of these fixed lists. Nothing is accepted because it merely
# looks like a word, flag or path, so an arbitrary argument (a passphrase, an identifier, a flag value) is withheld.
SAFE_FLAGS = {"-q", "-v", "-vv", "-x", "-s", "-U", "--quiet", "--verbose", "--ci", "--check", "--fix", "--no-cache-dir",
              "--frozen-lockfile", "--locked", "--release", "--all", "--workspace", "--no-install", "--upgrade",
              "--strict", "--no-color", "--dev", "--production", "--immutable", "--offline", "--prefer-offline",
              "--no-audit", "--no-fund", "--legacy-peer-deps", "--silent", "--if-present", "--no-progress",
              "--no-interaction", "--no-ansi", "--dry-run", "--diff", "--lib", "--bins", "--tests", "--examples",
              "--benches", "--all-targets", "--all-features", "--no-fail-fast", "--no-header", "--no-deps"}
SAFE_TOKENS = {"install", "i", "ci", "test", "tests", "run", "build", "lint", "check", "format", "fmt", "typecheck",
               "type-check", "verify", "validate", "plan", "init", "clean", "all", "compile", "package", "deps", "vet",
               "doc", "docs", "analyze", "tidy", "release", "debug", "unit", "integration", "coverage", "pytest",
               "unittest", "mypy", "ruff", "dev", "start", "diff", "status", "log", "lint-check", "test-all",
               ".", "./", "tests/", "test/", "src", "src/", "lib", "lib/", "app", "app/", "docs/", "tools", "tools/",
               "scripts", "scripts/"}
SEGMENT_SPLIT = re.compile(r"&&|\|\||;|\|")
SECRET_PREFIX = re.compile(r"(?i)(?:^|[/._-])(?:ghp_|gho_|ghs_|ghu_|github_pat|sk_|pk_|rk_|akia|asia|xox|eyj|glpat|sg\.)")
SAFE_DISPLAY_PATH = re.compile(r"^[A-Za-z0-9_./-]{1,100}$")


def _safe_segment(tokens: List[str]) -> bool:
    if not tokens:
        return False
    if tokens[0] == "cd":
        return len(tokens) == 2 and tokens[1] in SAFE_TOKENS
    tool, rest = tokens[0], tokens[1:]
    if tool not in SAFE_TOOLS:
        return False
    allowed = SAFE_SUBCOMMANDS.get(tool)
    if allowed is not None:
        match = next((sub for sub in allowed if tuple(rest[:len(sub)]) == sub), None)
        if match is None:
            return False
        rest = rest[len(match):]
    return all((token in SAFE_FLAGS or token in SAFE_TOKENS) and token.lower() not in DENIED_WORDS for token in rest)


def command_is_safe(command: str) -> bool:
    """Secure by default: a command is printed only if it is plain ASCII and every shell segment is a known build,
    test or lint tool whose other tokens are all on the closed lists of value-free flags and fixed words, and it also
    passes the credential keyword layer."""
    if not (command.isascii() and command.isprintable()) or credential_like(command):
        return False
    segments = SEGMENT_SPLIT.split(command)
    return all(_safe_segment(re.split(r"\s+", segment.strip(), flags=re.ASCII)) for segment in segments)


SAFE_CI_NAMES = {"ci", "main", "test", "tests", "build", "lint", "release", "deploy", "docs", "checks", "check", "pr",
                 "push", "pipeline", "pipelines", "codeql", "format", "unit", "integration", "e2e", "coverage",
                 "azure-pipelines", "config"}


def safe_display_path(path: str) -> bool:
    """A repository path is printed only in a plain, bounded shape without a token-like prefix or a long opaque run.
    The free-form file name of a CI file is printed only when it is one of a few fixed names."""
    for prefix in (".github/workflows/", ".azure-pipelines/"):
        if path.startswith(prefix) and path[len(prefix):].rsplit(".", 1)[0] not in SAFE_CI_NAMES:
            return False
    if path.startswith("azure-pipelines") and path.rsplit(".", 1)[0] not in SAFE_CI_NAMES:
        return False
    return bool(SAFE_DISPLAY_PATH.match(path)) and not SECRET_PREFIX.search(path) and not re.search(
        r"[A-Za-z0-9]{24,}", path)


def mask_url_userinfo(text: str) -> str:
    """Names and details only hold keys, images and paths; drop any user information they might contain."""
    text = URL_USERINFO_MASK.sub("***@", text)
    return BARE_USERINFO.sub("***@", text)


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _unquote(text: str) -> str:
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    return text


def _plain(text: str) -> str:
    """A plain YAML scalar without an inline comment (only when it holds no quotes, which could hide a `#`)."""
    text = text.strip()
    if "\"" not in text and "'" not in text:
        text = re.split(r"\s#", text, maxsplit=1)[0].strip()
    return _unquote(text)


def yaml_problem(text: str) -> Optional[str]:
    """A short parse note when the text is clearly not usable YAML (tab indentation, or no content at all)."""
    meaningful = False
    for number, line in enumerate(text.split("\n"), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if line[: len(line) - len(line.lstrip())].find("\t") >= 0:
            return f"tab indentation at line {number}"
        meaningful = True
    return None if meaningful else "file has no content"


def hcl_problem(text: str) -> Optional[str]:
    """A parse note when braces are unbalanced (comments and quoted strings ignored)."""
    cleaned = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    depth = 0
    for line in cleaned.split("\n"):
        line = re.sub(r"\"(?:\\.|[^\"\\])*\"", "\"\"", line)
        line = re.split(r"(?:#|//)", line, maxsplit=1)[0]
        depth += line.count("{") - line.count("}")
        if depth < 0:
            return "unbalanced closing brace"
    return None if depth == 0 else "unclosed brace"


def scan_commands(text: str, keys: Tuple[str, ...]) -> List[Tuple[int, str, str, bool]]:
    """List (line, key, command, withheld) for block scalars (`|`, `>`), inline values and `-` lists under the keys.

    Blank lines and comments are skipped and each distinct command is returned once, with its first line. A command
    is `withheld` unless it passes `command_is_safe`; a multi-line item or any block holding a withheld line is
    withheld as a whole.
    """
    lines = text.split("\n")
    found: List[List[Any]] = []
    seen: Set[str] = set()

    def add(number: int, key: str, command: str, flagged: bool = False) -> None:
        command = command.strip()
        if command and command not in seen:
            seen.add(command)
            found.append([number, key, command, flagged or not command_is_safe(command)])

    def block(start: int, parent_indent: int, key: str) -> int:
        """Block scalar lines, one command per line. Joined `\\` continuations count as multi-line, and if any
        line of the block is withheld the whole block is (quoting and heredocs are never parsed)."""
        j = start
        first = len(found)
        pending: Optional[Tuple[int, str]] = None
        joined = False

        def flush() -> None:
            nonlocal pending, joined
            if pending:
                add(pending[0], key, pending[1], flagged=joined)
            pending, joined = None, False

        while j < len(lines):
            raw = lines[j]
            if raw.strip() and _indent(raw) <= parent_indent:
                break
            content = raw.strip()
            j += 1
            if not content or content.startswith("#"):
                flush()  # a continuation never joins across a blank or comment line
                continue
            if pending:
                pending, joined = (pending[0], pending[1].rstrip("\\").rstrip() + " " + content), True
            else:
                pending = (j, content)
            if pending[1].endswith("\\"):
                joined = True
                continue
            flush()
        flush()
        if any(entry[3] for entry in found[first:]):
            for entry in found[first:]:
                entry[3] = True
        return j

    i = 0
    while i < len(lines):
        match = KEY_LINE.match(lines[i])
        if not match or match.group(3) not in keys:
            i += 1
            continue
        key = match.group(3)
        key_col = len(match.group(1)) + len(match.group(2))
        value = (match.group(4) or "").strip()
        if value.startswith("#"):
            value = ""
        if BLOCK_SCALAR.match(value):
            i = block(i + 1, key_col, key)
        elif value:
            if value.startswith("["):
                for part in re.findall(r"\"([^\"]*)\"|'([^']*)'|([^,\[\]]+)", value):
                    add(i + 1, key, next(p for p in part if p) if any(part) else "")
            elif not value.startswith(("*", "!")):
                add(i + 1, key, _plain(value))
            i += 1
        else:
            j, item_indent, last = i + 1, None, None
            while j < len(lines):
                raw = lines[j]
                stripped = raw.strip()
                if not stripped or stripped.startswith("#"):
                    j += 1
                    continue
                indent = _indent(raw)
                is_item = stripped == "-" or stripped.startswith("- ")
                if is_item and indent >= key_col:
                    if item_indent is None:
                        item_indent = indent
                    if indent < item_indent:
                        break
                    if indent == item_indent:
                        body = stripped[1:].strip()
                        if BLOCK_SCALAR.match(body):
                            j = block(j + 1, indent, key)
                            last = None
                            continue
                        if body and not body.startswith(("*", "!", "#")):
                            before = len(found)
                            add(j + 1, key, _plain(body))
                            last = before if len(found) > before else None
                    j += 1
                elif item_indent is not None and indent > item_indent and last is not None:
                    found[last][2] = found[last][2] + " " + _plain(stripped)
                    found[last][3] = True  # a multi-line list item is never printed
                    j += 1
                else:
                    break
            i = i + 1 if item_indent is None else j
    return [(int(n), str(k), str(c), bool(w)) for n, k, c, w in found]


class _Context:
    def __init__(self, repo: Path, files: List[str]) -> None:
        self.repo = repo
        self.files = sorted(f for f in files if not f.startswith(".ai-dev-workflow/"))
        self.items: List[Dict[str, Any]] = []
        self.skipped: List[Dict[str, str]] = []
        self.skipped_total = 0
        self._cache: Dict[str, Optional[str]] = {}
        self._skip_seen: Set[str] = set()
        self._keys: Set[Tuple[Any, ...]] = set()

    def _skip(self, rel: str, reason: str) -> None:
        if rel in self._skip_seen:
            return
        self._skip_seen.add(rel)
        self.skipped_total += 1
        if len(self.skipped) < MAX_LISTED_SKIPS:
            self.skipped.append({"path": rel if safe_display_path(rel) else PATH_WITHHELD, "reason": reason})

    def _unsafe(self, rel: str) -> Optional[Tuple[Optional[os.stat_result], Optional[str]]]:
        try:
            meta = (self.repo / rel).lstat()
        except OSError:
            return None
        if stat.S_ISLNK(meta.st_mode) or bool(getattr(meta, "st_file_attributes", 0) & 0x400):
            return meta, "symlink not followed"
        if not stat.S_ISREG(meta.st_mode):
            return meta, "not a regular file"
        return meta, None

    def text(self, rel: str) -> Optional[str]:
        """The file's text, or None (with a named skip reason) when it cannot be read safely."""
        if rel in self._cache:
            return self._cache[rel]
        result: Optional[str] = None
        checked = self._unsafe(rel)
        if checked is None:
            self._skip(rel, "not accessible (missing or lstat failed)")
        else:
            meta, reason = checked
            assert meta is not None
            if reason is None and meta.st_size > MAX_MANIFEST_BYTES:
                reason = f"larger than {MAX_MANIFEST_BYTES // 1024} KiB"
            if reason is None:
                # The bounded safe reader enforces the size cap itself, so a file that grows after the check is
                # still refused rather than read in full.
                result = read_manifest(self.repo, rel, max_bytes=MAX_MANIFEST_BYTES)
                if result is None:
                    reason = "unreadable or changed while reading"
            if reason:
                self._skip(rel, reason)
        self._cache[rel] = result
        return result

    def present(self, rel: str) -> bool:
        """A regular, non-symlink file exists (its content is not read)."""
        checked = self._unsafe(rel)
        if checked is None:
            self._skip(rel, "not accessible (missing or lstat failed)")
            return False
        if checked[1]:
            self._skip(rel, checked[1])
            return False
        return True

    def add(self, category: str, name: str, path: str, detail: str, confidence: str, line: Optional[int] = None,
            note: Optional[str] = None, tool: Optional[str] = None) -> None:
        key = (category, name, path, line, detail)
        if key in self._keys:
            return
        self._keys.add(key)
        evidence: Dict[str, Any] = {"path": path if safe_display_path(path) else PATH_WITHHELD,
                                    "detail": mask_url_userinfo(detail)}
        if line is not None:
            evidence["line"] = line
        item: Dict[str, Any] = {"category": category, "name": mask_url_userinfo(name), "evidence": evidence,
                                "confidence": confidence}
        if note:
            item["note"] = note
        if tool:
            item["tool"] = tool
        self.items.append(item)


def _base(rel: str) -> str:
    return PurePosixPath(rel).name


TAG_PREFIX = re.compile(r"(?i)(?:^|[._-])(?:ghp_|gho_|ghs_|ghu_|github_pat|sk_|pk_|rk_|akia|asia|xox|eyj|glpat|sg\.)")


def display_image(raw: str) -> str:
    """An image reference without user information or digest, and with a key-like tag or odd name withheld."""
    image = raw.strip("\"'")
    if "@" in image:  # everything up to the last `@` is user information, unless it is a digest
        head, tail = image.rsplit("@", 1)
        image = head if re.match(r"^sha256:[0-9a-f]{64}$", tail) else tail
    last = image.rsplit("/", 1)[-1]
    name, tag = image, None
    if ":" in last:
        name, tag = image[:image.rindex(":")], image[image.rindex(":") + 1:]
    if not re.match(r"^[A-Za-z0-9_./:${}-]+$", name) or SECRET_PREFIX.search(name):
        return "[image withheld]"
    if tag is not None:
        mixed = len(tag) >= 16 and "." not in tag and re.search(r"\d", tag) and re.search(r"[A-Za-z]", tag)
        if not re.match(r"^[A-Za-z0-9_.${}-]{1,24}$", tag) or TAG_PREFIX.search(tag) or mixed:
            return name + ":[tag withheld]"
        return f"{name}:{tag}"
    return name


def _image_database(image: str) -> Optional[str]:
    repo = image.split("@", 1)[0].rsplit("/", 1)[-1].split(":", 1)[0].lower()
    return DB_IMAGES.get(repo)


# -- databases ---------------------------------------------------------------------------------------------
def _dependency_match(token: str) -> Optional[Tuple[str, str]]:
    lowered = token.lower().strip("\"',")
    for db, deps in DB_DEPENDENCIES.items():
        for dep in deps:
            if lowered == dep or ("/" in dep and lowered.endswith("/" + dep)):
                return dep, db
    return None


def _databases(ctx: _Context) -> None:
    dirs: Dict[str, int] = {}
    for rel in ctx.files:
        base = _base(rel).lower()
        if base in DEPENDENCY_FILES or re.match(r"requirements[^/]*\.txt$", base):
            body = ctx.text(rel)
            if body is not None:
                _dependency_databases(ctx, rel, body)
        elif base == "alembic.ini" and ctx.present(rel):
            ctx.add("databases", "Alembic migrations", rel, "alembic.ini", "high")
        parts = rel.split("/")[:-1]
        for index, part in enumerate(parts):
            if part.lower() in MIGRATION_DIRS:
                directory = "/".join(parts[: index + 1])
                dirs[directory] = dirs.get(directory, 0) + 1
                break
    for directory, count in sorted(dirs.items()):
        ctx.add("databases", "Migrations directory", directory + "/", f"{count} file(s) in a directory named "
                f"{PurePosixPath(directory).name}", "low")


def _package_json_databases(ctx: _Context, rel: str, body: str) -> bool:
    try:
        data = json.loads(body)
    except ValueError:
        return False
    names: List[str] = []
    for section in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        deps = data.get(section) if isinstance(data, dict) else None
        names += [n for n in deps if isinstance(n, str)] if isinstance(deps, dict) else []
    reported: Set[str] = set()
    for name in names:
        match = _dependency_match(name)
        if match and match[1] not in reported:
            reported.add(match[1])
            line = next((n for n, text in enumerate(body.split("\n"), 1) if f'"{name}"' in text), None)
            ctx.add("databases", match[1], rel, f"dependency: {name}", "medium", line)
    return True


def _dependency_databases(ctx: _Context, rel: str, body: str) -> None:
    if _base(rel).lower() == "package.json" and _package_json_databases(ctx, rel, body):
        return
    reported: Set[str] = set()
    for number, line in enumerate(body.split("\n"), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "//")):
            continue
        for token in re.findall(r"[A-Za-z0-9_][A-Za-z0-9_.\-/]*", stripped):
            match = _dependency_match(token)
            if match and match[1] not in reported:
                reported.add(match[1])
                ctx.add("databases", match[1], rel, f"dependency: {match[0]}", "medium", number)


# -- docker ------------------------------------------------------------------------------------------------
def _is_compose(base: str) -> bool:
    return bool(re.match(r"^(?:docker-)?compose(?:\.[\w.-]+)?\.ya?ml$", base.lower()))


def _is_dockerfile(base: str) -> bool:
    lowered = base.lower()
    return lowered == "dockerfile" or lowered.startswith("dockerfile.") or lowered.endswith(".dockerfile")


def _docker(ctx: _Context) -> None:
    for rel in ctx.files:
        base = _base(rel)
        if _is_dockerfile(base):
            body = ctx.text(rel)
            if body is not None:
                _dockerfile(ctx, rel, body)
        elif _is_compose(base):
            body = ctx.text(rel)
            if body is not None:
                _compose(ctx, rel, body)
        elif base == ".dockerignore" and ctx.present(rel):
            ctx.add("docker", ".dockerignore", rel, ".dockerignore file", "high")


def _dockerfile(ctx: _Context, rel: str, body: str) -> None:
    ctx.add("docker", "Dockerfile", rel, "Dockerfile", "high")
    stages: Set[str] = set()
    for number, line in enumerate(body.split("\n"), 1):
        match = re.match(r"(?i)^\s*FROM\s+(?:--\S+\s+)*(\S+)(?:\s+AS\s+(\S+))?", line)
        if not match:
            continue
        image = display_image(match.group(1))
        if match.group(2):
            stages.add(match.group(2).lower())
        if image.lower() == "scratch" or image.lower() in stages:
            continue
        confidence = "medium" if "$" in image else "high"
        ctx.add("docker", f"Base image {image}", rel, f"FROM {image}", confidence, number)
        database = _image_database(image)
        if database:
            ctx.add("databases", database, rel, f"FROM {image}", confidence, number)


def _compose(ctx: _Context, rel: str, body: str) -> None:
    problem = yaml_problem(body)
    lines = body.split("\n")
    services_at = next((n for n, text in enumerate(lines) if re.match(r"^services\s*:\s*(?:#.*)?$", text)), None)
    if problem is None and services_at is None:
        problem = "no services key found"
    if problem:
        ctx.add("docker", "Compose file", rel, "compose file name", "low", note=f"parse note: {problem}")
        return
    ctx.add("docker", "Compose file", rel, "services:", "high", (services_at or 0) + 1)
    assert services_at is not None
    service_indent: Optional[int] = None
    current: Optional[Tuple[str, int]] = None
    images: Dict[str, Tuple[str, int]] = {}
    names: List[Tuple[str, int]] = []
    for number in range(services_at + 1, len(lines)):
        raw = lines[number]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = _indent(raw)
        if indent == 0:
            break
        if service_indent is None:
            service_indent = indent
        if indent == service_indent:
            name_key = re.match(r"^([\w.-]+)\s*:\s*(?:#.*)?$", stripped)
            current = (name_key.group(1), number + 1) if name_key else None
            if current:
                names.append(current)
        elif current and indent > service_indent:
            image_key = re.match(r"^image\s*:\s*(\S+)", stripped)
            if image_key:
                images[current[0]] = (display_image(_plain(image_key.group(1))), number + 1)
    for service, service_line in names:
        ctx.add("docker", f"Compose service {service}", rel, f"service: {service}", "high", service_line)
        image = images.get(service)
        if image:
            ctx.add("docker", f"Compose image {image[0]}", rel, f"image: {image[0]}", "high", image[1])
            database = _image_database(image[0])
            if database:
                ctx.add("databases", database, rel, f"image: {image[0]} (service {service})", "high", image[1])
                continue
        database = DB_SERVICE_NAMES.get(service.lower())
        if database and not (image and _image_database(image[0])):
            ctx.add("databases", database, rel, f"service name: {service}", "low", service_line)


# -- infrastructure as code --------------------------------------------------------------------------------
K8S_API = re.compile(r"^apiVersion\s*:\s*\S+", re.M)
K8S_KIND = re.compile(r"^kind\s*:\s*([A-Za-z0-9]+)\s*(?:#.*)?$", re.M)
TEMPLATE_JSON = re.compile(r"(?i)(?:template|cloudformation|cfn)[^/]*\.(?:json|template)$|\.template$")


def _line_of(body: str, pattern: "re.Pattern[str]") -> Optional[int]:
    match = pattern.search(body)
    return body.count("\n", 0, match.start()) + 1 if match else None


def _add_yaml(ctx: _Context, name: str, rel: str, detail: str, confidence: str, body: str,
              line: Optional[int] = None, note: Optional[str] = None, is_yaml: bool = True) -> None:
    """Add an infrastructure item; clearly malformed YAML (tabs, no content) is reported at low confidence."""
    problem = yaml_problem(body) if is_yaml else None
    if problem:
        ctx.add("infrastructure", name, rel, detail, "low", line, note=f"parse note: {problem}")
    else:
        ctx.add("infrastructure", name, rel, detail, confidence, line, note)


def _iac(ctx: _Context) -> None:
    for rel in ctx.files:
        base = _base(rel)
        lowered = base.lower()
        if lowered.endswith((".tf", ".tf.json")) or lowered == ".terraform.lock.hcl":
            body = ctx.text(rel)
            if body is not None:
                problem = hcl_problem(body) if lowered.endswith(".tf") else None
                if problem:
                    ctx.add("infrastructure", "Terraform", rel, "terraform file name", "low",
                            note=f"parse note: {problem}")
                else:
                    ctx.add("infrastructure", "Terraform", rel, "terraform file", "high")
            continue
        named = None
        if re.match(r"^pulumi(?:\.[\w-]+)?\.ya?ml$", lowered):
            named = ("Pulumi", base)
        elif lowered in ("chart.yaml", "chart.yml"):
            named = ("Helm chart", "Chart.yaml")
        elif lowered in ("helmfile.yaml", "helmfile.yml"):
            named = ("Helm chart", base)
        elif lowered in ("kustomization.yaml", "kustomization.yml"):
            named = ("Kustomize", base)
        if named:
            body = ctx.text(rel)
            if body is not None:
                _add_yaml(ctx, named[0], rel, named[1], "high", body)
        elif lowered == "ansible.cfg":
            if ctx.present(rel):
                ctx.add("infrastructure", "Ansible config", rel, "ansible.cfg", "high")
        elif lowered.endswith((".yaml", ".yml")) or TEMPLATE_JSON.search(base):
            _sniff_yaml(ctx, rel, lowered)


def _sniff_yaml(ctx: _Context, rel: str, lowered: str) -> None:
    if any(pattern.match(rel) for _, pattern, _ in CI_FILES) or _is_compose(lowered):
        return
    body = ctx.text(rel)
    if body is None:
        return
    is_yaml = lowered.endswith((".yaml", ".yml"))
    if re.search(r"^\s*[\"']?AWSTemplateFormatVersion[\"']?\s*:", body, re.M):
        name = "AWS SAM" if re.search(r"AWS::Serverless-2016-10-31", body) else "CloudFormation"
        _add_yaml(ctx, name, rel, "AWSTemplateFormatVersion", "high", body,
                  _line_of(body, re.compile(r"AWSTemplateFormatVersion")), is_yaml=is_yaml)
        return
    if re.search(r"AWS::Serverless-2016-10-31", body):
        _add_yaml(ctx, "AWS SAM", rel, "Transform: AWS::Serverless-2016-10-31", "high", body,
                  _line_of(body, re.compile(r"AWS::Serverless-2016-10-31")), is_yaml=is_yaml)
        return
    if not is_yaml:
        return
    if K8S_API.search(body) and K8S_KIND.search(body):
        kinds = [k for k in dict.fromkeys(K8S_KIND.findall(body)) if k not in K8S_KINDS_SKIP]
        if kinds:
            templated = "{{" in body
            _add_yaml(ctx, "Kubernetes manifest", rel, "kind: " + ", ".join(kinds),
                      "medium" if templated else "high", body, _line_of(body, K8S_KIND),
                      note="parse note: helm-style template markers present" if templated else None)
        return
    if re.search(r"^\s*-?\s*hosts\s*:\s*\S", body, re.M) and re.search(
            r"^\s+(?:tasks|roles|pre_tasks|post_tasks)\s*:", body, re.M):
        _add_yaml(ctx, "Ansible playbook", rel, "hosts: with tasks/roles", "high", body,
                  _line_of(body, re.compile(r"^\s*-?\s*hosts\s*:", re.M)))


# -- CI ----------------------------------------------------------------------------------------------------
def _ci(ctx: _Context) -> None:
    for rel in ctx.files:
        for system, pattern, keys in CI_FILES:
            if not pattern.match(rel):
                continue
            body = ctx.text(rel)
            if body is None:
                break
            problem = yaml_problem(body)
            if problem:
                ctx.add("ci", system, rel, "CI file name", "low", note=f"parse note: {problem}")
                break
            ctx.add("ci", system, rel, "CI configuration file", "high")
            for number, key, command, withheld in scan_commands(body, keys):
                if withheld:
                    ctx.add("ci", WITHHELD, rel, f"{key}:", "high", number, tool=_command_tool(command))
                    continue
                shown = command if len(command) <= MAX_COMMAND_CHARS else command[:MAX_COMMAND_CHARS] + "..."
                ctx.add("ci", shown, rel, f"{key}:", "high", number)
            break


# -- instruction files -------------------------------------------------------------------------------------
def _instructions(ctx: _Context) -> None:
    for rel in ctx.files:
        base = _base(rel).lower()
        label: Optional[str] = INSTRUCTION_FILES.get(base)
        if rel == ".cursorrules":
            label = "Cursor rules"
        elif rel.startswith(".cursor/rules/") and base.endswith((".mdc", ".md")):
            label = "Cursor rules"
        elif rel == ".github/copilot-instructions.md":
            label = "Copilot instructions"
        elif rel.startswith(".github/instructions/") and base.endswith(".instructions.md"):
            label = "Copilot instructions"
        if label and ctx.present(rel):
            ctx.add("instructions", label, rel, _base(rel), "high")


# -- tools -------------------------------------------------------------------------------------------------
def _on_path(tool: str) -> bool:
    """Found on PATH as an executable regular file; it is never run."""
    found = shutil.which(tool)
    return bool(found) and os.path.isfile(str(found)) and os.access(str(found), os.X_OK)


def _command_tool(command: str) -> Optional[str]:
    """The first known tool in the command's segments (assignments, env, sudo and time prefixes skipped)."""
    for segment in SEGMENT_SPLIT.split(command):
        words = segment.split()
        while words and (re.match(r"^[A-Za-z_]\w*=", words[0]) or os.path.basename(words[0]) in ("sudo", "exec", "time", "env")):
            words.pop(0)
        tool = CI_TOOL_WORDS.get(os.path.basename(words[0])) if words else None
        if tool:
            return tool
    return None


def _tools(ctx: _Context) -> None:
    implied: Dict[str, Dict[str, Any]] = {}
    for item in list(ctx.items):
        if item["category"] == "docker":
            tool: Optional[str] = "docker"
            confidence = item["confidence"]
            label = item["name"]
        elif item["category"] == "ci" and item["evidence"].get("line") is not None:
            tool = item.get("tool") or _command_tool(item["name"])
            confidence = "medium"  # inferred from a command
            label = "CI command"
        else:
            tool = ITEM_TOOLS.get((item["category"], item["name"]))
            confidence = item["confidence"]
            label = item["name"]
        if not tool:
            continue
        entry = implied.setdefault(tool, {"path": item["evidence"]["path"], "confidence": confidence, "by": []})
        if RANK[confidence] > RANK[entry["confidence"]]:
            entry["confidence"] = confidence
        if label not in entry["by"]:
            entry["by"].append(label)
    for tool in sorted(implied):
        entry = implied[tool]
        ctx.items.append({
            "category": "tools", "name": tool, "found": _on_path(tool),
            "evidence": {"path": entry["path"], "detail": "implied by " + ", ".join(entry["by"][:3])},
            "confidence": entry["confidence"]})


# -- public API --------------------------------------------------------------------------------------------
def detect_report(repo: Path) -> Dict[str, Any]:
    """Build the read-only detection report for a repository."""
    ctx = _Context(repo, project_files(repo))
    for matcher in (_databases, _iac, _docker, _ci, _instructions):
        matcher(ctx)
    _tools(ctx)
    order = {name: index for index, name in enumerate(CATEGORIES)}
    items = sorted(ctx.items, key=lambda i: (order[i["category"]], i["evidence"]["path"],
                                              i["evidence"].get("line") or 0, i["name"]))
    counts = {name: sum(1 for i in items if i["category"] == name) for name in CATEGORIES}
    return {"read_only": True, "items": items, "skipped": sorted(ctx.skipped, key=lambda s: s["path"]),
            "skipped_total": ctx.skipped_total,
            "summary": counts}


def render_report(report: Dict[str, Any]) -> str:
    """The report as text, grouped by category."""
    lines = ["Detection report (read-only: nothing was written, applied or run)."]
    if not report["items"]:
        lines.append("Nothing was detected.")
    for category in CATEGORIES:
        group = [i for i in report["items"] if i["category"] == category]
        if not group:
            continue
        lines.append("")
        lines.append(f"{CATEGORY_TITLES[category]} ({len(group)})")
        for item in group:
            evidence = item["evidence"]
            where = evidence["path"] + (f":{evidence['line']}" if "line" in evidence else "")
            if category == "tools":
                lines.append(f"  [{'found' if item['found'] else 'missing'}] {item['name']} - {evidence['detail']} "
                             f"({where}, {item['confidence']})")
                continue
            lines.append(f"  [{item['confidence']}] {item['name']} - {where} {evidence['detail']}")
            if item.get("note"):
                lines.append(f"      {item['note']}")
    if report["skipped"]:
        lines.append("")
        lines.append(f"Skipped files ({report['skipped_total']})")
        for skipped in report["skipped"]:
            lines.append(f"  {skipped['path']} - {skipped['reason']}")
        if report["skipped_total"] > len(report["skipped"]):
            lines.append(f"  ... and {report['skipped_total'] - len(report['skipped'])} more")
    return "\n".join(lines)
