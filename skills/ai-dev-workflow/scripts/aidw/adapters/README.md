# Declarative adapter format (version 1)

`schema/adapter-v1.schema.json` defines one JSON adapter. The bundled registry
loads `bundled/*.json` in filename order and rejects the entire bundle if any
document is invalid or an ID repeats. The bundled synthetic example is test
data; adapters do not affect `init --discover` until a separate conversion.

Each `detect` entry has exactly one operator. All entries must match:

| Operator | Operand | Meaning |
| --- | --- | --- |
| `file` | relative file path | Eligible regular file exists. |
| `glob` | relative pattern with `*` or `?` | Case-sensitive match against eligible repository-relative paths. Wildcards can cross `/`; no bracket classes. |
| `contains` | `path` and `literal` | Bounded UTF-8 file contains that exact text. |
| `json_has` | `path` and dotted `key` | Each segment is an object key; arrays are not traversed. |
| `toml_has` | `path` and dotted `key` | Key exists in the conservative TOML subset below. |

The TOML subset accepts bare ASCII table and key names, single-line quoted
strings, booleans, ordinary integers/decimals, and flat arrays of those scalar
values. Comments outside strings are ignored. Quoted or dotted assignment keys,
array tables, multiline strings, nested arrays, dates, unsupported escapes and
other syntax return an explicit evaluation error. This same parser runs on
Python 3.9 and later; it never guesses key presence from unsupported text.

Evaluation accepts an absolute repository root, a sorted eligible relative-path
inventory, and an optional component root. Paths and opened file handles are
checked before reading. Missing evidence is a nonmatch; unsafe, malformed,
unreadable or over-limit evidence is an error. Manifest reads and adapter JSON
files are limited to 256 KiB, inventory to 4,096 paths, glob evidence to 64
paths, bundle size to 128 adapters, and conditions/check proposals to 32 each.
Reasons never quote manifest contents. A declared confidence label is returned
only with a successful match and its repository-relative evidence paths.

Proposed check commands are inert metadata. Loading or evaluating an adapter
does not run a command, change setup, or write project configuration.
