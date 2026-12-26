# bsql

Single-binary SQL formatter and linter written in Blood.

Targets Postgres, SQLite, Snowflake, and BigQuery, including dbt/Jinja repositories. CI output includes SARIF 2.1.0.

## Status

`0.1.0-dev`. This tree includes the CLI, a lossless SQL lexer, a fault-tolerant lossless CST parser, and a deterministic SQL/dbt formatter. Lint rules land in later v0.1 work.

## Usage

```
bsql lint [options] [path...]
bsql fmt  [options] [path...]
bsql --help
bsql --version
```

Options:

- `--dialect <postgres|sqlite|snowflake|bigquery>`
- `--format <tty|diff|json|sarif>`
- `--check` — exit `1` when files would change or have findings
- `--diff` — print a unified diff and exit `1` when files would change
- `--fix` — apply safe lint fixes

`bsql fmt` reprints SQL from the lossless CST. Files are rewritten in place only when the formatted text differs. `-` reads stdin and writes formatted SQL to stdout. `--check` does not modify files. `--diff` prints `--- <path>` / `+++ <path>` hunks. Comments, string literals, quoted identifiers, and dbt/Jinja tags are preserved. Empty or whitespace-only input formats to empty output.

`lint` still parses arguments, loads each path (or stdin for `-` / no paths), and runs the lexer and CST parser. Unknown flags, missing flag values, invalid dialect/format, unknown subcommands, IO errors, and non-UTF-8 input exit `2`. Exit `1` is reserved for lint or format differences.

## Development

Requires Blood `v0.0.23` and Clang 16+.

```
blood check
blood lint
blood test
blood build -o bsql
```
