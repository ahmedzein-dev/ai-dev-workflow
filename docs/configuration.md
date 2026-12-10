# Configuration

Each project's setup lives in `.ai-dev-workflow/config.json`, created by `workflow.py init` after you confirm the
choices. You can edit it by hand afterwards (it is not part of any approval).

```json
{
  "schema": 1,
  "project": "example-app",
  "standards": ["AGENTS.md"],
  "spec_template": ".ai-dev-workflow/templates/example-spec-template.md",
  "spec_rules": ".ai-dev-workflow/templates/example-spec-template.rules.json",
  "template_source": "file:example-spec-template.md",
  "records": {"commit": "all"},
  "checks": [ … ],
  "rules": [ … ]
}
```

| Field | Meaning |
|---|---|
| `standards` | Instruction files every agent reads before planning, implementing and auditing (CLAUDE.md, AGENTS.md, …) |
| `spec_template`, `spec_rules` | The project's template and optional rules file, copied by `init` — see [templates-and-rules.md](templates-and-rules.md) |
| `template_source` | Where the template came from (`user:<name>` or `file:<name>`); no absolute paths are stored |
| `records.commit` | `all`, `config-only` or `none` |
| `setup` | What `init` recommended and what you chose (`recommended`, `chosen`), plus later `changes` |
| `checks` | Verification commands (below) |
| `rules` | Patterns for the `rule-scan` check (below) |

Change settings with `workflow.py init --update` and `--commit <mode>`, `--standards <files>`, `--template <template>`
(not while a task is open), `--add-check <id>=<command>` or `--without-check <id>`. A check may also carry `explain`,
the one-line description shown during setup.

## Checks

```json
{"id": "analyze", "name": "flutter analyze", "command": "flutter analyze", "parser": "dart-analyzer",
 "fail_on": ["error", "warning", "new"], "required": true}
```

| Field | Meaning |
|---|---|
| `id`, `name` | How the check is referred to (`workflow.py run <task> <id>`) |
| `command` | Run from the repository root without a shell; the first word is looked up on PATH. Shell syntax (`&&`, `\|`, `;`, `<`, `>`, `$VAR`, backticks, parentheses, line breaks), a shell builtin as first word (`cd`, `export`, `exit`, `source`, `set`, `.`, `read`, …) and a leading `NAME=value` are refused, because they would not do what they appear to do. Use an explicit shell for those: `sh -c 'cd app && flutter test'`, `bash -c …`, `cmd /c …`; the `-c` script must be one quoted string and an unquoted `&&` after `sh run.sh` is refused, because the shell would hand it to the script as an argument and the second command would never run. A `$` or backtick in double quotes is accepted only inside that `-c` script, and wrapper words are accepted only as `env [-i] [-u NAME] [NAME=value]`, `nice [-n N]`, `timeout DURATION` or bare (`nohup`, `time`, `exec`, `sudo`, `xargs`, `setsid`, `stdbuf`, `arch`, `caffeinate`); any other wrapper option is refused, as are wrappers that take their own argument first (`flock`, `chroot`, `taskset`, `script`, `ionice`, `chrt`, `doas`, `watch`, `unbuffer`, `builtin`, `eval`, `command`), and a builtin or an unquoted `-c` script behind a wrapper is refused too. On Windows write paths with backslashes unquoted or in double quotes; a backslash directly before a double quote follows the C-runtime rules (`\"` is a literal quote), and a command whose meaning that changes is shown with both readings and needs the owner's explicit review (`trust --accept-reinterpretation`), while an ambiguous one is refused with a rewrite hint; a `.bat`/`.cmd` first word is refused when an argument contains `& \| < > ^ % !` or a double quote |
| `required` | Must have a fresh result before the audit and for a Completed status |
| `when` | Makes a required check conditional; the agent may then record it as not applicable, with a reason |
| `accepts_args` | Allows extra arguments: `run <task> test -- path/to/test` |
| `timeout_s` | Default 1800; from 1 to 604800 (a value outside that range records the check `blocked`). When it passes, the whole process tree of the check is stopped (SIGTERM to the process group, 5 seconds of grace, then SIGKILL; a job object on Windows), not only the direct child. The check's standard input is closed, and a background process it leaves running after a normal exit is terminated |
| `parser` | `dart-analyzer`: counts issues by severity (Dart/Flutter analyzer output) and accepts the run only when the output is recognized, has a summary line, its issue count matches the parsed lines and the exit code is the one that output implies. Verified with Dart 3.14.0 and Flutter 3.50.0 default (human) format; `--format=machine` is not supported. If your SDK prints something different, the run fails closed: report the output and `--version` |
| `fail_on` | For the analyzer parser: any of `error`, `warning`, `info`, and `new` (issues not in the baseline) |
| `builtin` | Instead of a command: `json-key-parity` (with `files`), `rule-scan`, `manifest-diff` (with `files`) |

Results are recorded in `state.json` and summarized in `verification.md`, each with a fingerprint of the code. When
the code changes, the result is stale. Commits do not change the fingerprint.

### Evidence recorded with a result and optional logs

No configuration key controls the evidence. A result whose process started records `environment` (HEAD, operating
system, engine Python and the tool versions the project declares in `.tool-versions`, `.python-version`, `.nvmrc`,
`.node-version`, `package.json`, `pubspec.yaml` and `pyproject.toml`; never probed) and the runner's output digest.
`workflow.py run <task> <id> --keep-log` (a command-line option only, off by default, not for built-in checks) keeps
the redacted output in a log outside the project; nothing in `config.json` or an environment variable can turn it on
or move it. See `docs/security.md` (Check evidence and optional logs).

### Check scope declaration (F2.5.3)

A required command check may carry a scope, written by `init --update` and never by hand:

| Key | Meaning |
|---|---|
| `depends_on` | Up to 32 project-relative paths or globs (`*`, `**`, `?`; no `..`, backslash or control characters). While only other files change, the result stays current. |
| `toolchain` | Up to 16 tool names from the environment table; the result goes stale when a listed tool's recorded version differs and is `not-established` when it is unavailable. |
| `env` | Up to 16 environment variable names (names that suggest a secret, such as password, token, key, secret or credential, are refused); the result records whether each is unset, empty or set, with a digest, never the value (values over 256 characters or secret-like are `not-established`). |

The declaration is honored only with a matching record in `setup.scope_approvals` (the owner's words, up to 500 characters, with a digest, the agent, the time and channel A0). Built-in checks and checks with a parser use the whole-repository scope only, as does a declaration that matches no file, cannot be listed or has no record. A check named for privacy, security, secrets or a scan needs the pattern `**`. A declared scope changes the check definition, so earlier results are stale until the check runs again.

### Built-in checks

- **`json-key-parity`** — the listed JSON files (for example translation files) must have the same keys. Gaps that
  existed before the task are reported as pre-existing.
- **`rule-scan`** — applies `rules` to the files the task changed, and fails only on violations the task introduced.
- **`manifest-diff`** — compares dependency manifests (`pubspec.yaml`, `package.json`, `requirements.txt`) with the
  state before implementation. New dependencies fail the check until the user's approval is recorded with
  `workflow.py decision <task> --text "Approved adding <name>" --evidence "<their words>"`.

### Analyzer baseline

Right after the plan is approved and before the first code edit, the agent captures existing analyzer issues:
`workflow.py run <task> analyze --baseline`. Later runs separate issues the task introduced from issues that were
already there (`preexisting` status, which caps the outcome at Completed with Limitations).

## Rule scans

```json
{"id": "no-print", "pattern": "(?<![\\w.])print\\(", "paths": ["lib/**/*.dart"], "exclude": ["lib/dev/**"],
 "max_per_file": 0, "severity": "error", "message": "Remove debug print() calls from production code."}
```

| Field | Meaning |
|---|---|
| `pattern` | Python regular expression, matched per file (multiline) |
| `paths`, `exclude` | Glob patterns (`**` matches directories) |
| `max_per_file` | Allowed matches per file (default 0) — for example 1 for "one class of this kind per file" |
| `severity` | `error` fails the check; `warning` is listed in the summary |

Rule scans are a safety net for rules that can be expressed as patterns. They do not replace the audit against the
full standards files.

## PROJECT.md

Notes every agent reads with the standards files: instruction conflicts and how they were resolved, the audit
checklist (pointers to the sections of the standards files the audit must check), testing conventions, and anything
the setup could not detect. Pass your own with `init --project-notes <file>`.

## Starting points

[`examples/configs/flutter.json`](../examples/configs/flutter.json) and
[`examples/configs/node.json`](../examples/configs/node.json) can be passed to `init --config`.
