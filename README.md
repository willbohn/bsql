# bsql

Single-binary SQL formatter and linter written in Blood.

Targets Postgres, SQLite, Snowflake, and BigQuery, including dbt/Jinja repositories. CI output includes SARIF 2.1.0.

## Status

`0.1.0-dev`. This tree includes the CLI, a lossless SQL lexer, a fault-tolerant lossless CST parser, a deterministic SQL/dbt formatter, a SQL/dbt lint rule engine with `--fix`, and SARIF 2.1.0 output.

## Usage

```
bsql lint [options] [path...]
bsql fmt  [options] [path...]
bsql --help
bsql --version
```

Options:

- `--dialect <postgres|sqlite|snowflake|bigquery>`
- `--format <text|tty|diff|json|sarif>`
- `--config <path>` — load `bsql.toml` (defaults to `./bsql.toml` when present)
- `--check` — exit `1` when files would change or have findings
- `--diff` — print a unified diff and exit `1` when files would change
- `--fix` — apply safe lint fixes

`bsql fmt` reprints SQL from the lossless CST. Files are rewritten in place only when the formatted text differs. `-` reads stdin and writes formatted SQL to stdout. `--check` does not modify files. `--diff` prints `--- <path>` / `+++ <path>` hunks. Comments, string literals, quoted identifiers, and dbt/Jinja tags are preserved. Empty or whitespace-only input formats to empty output.

`bsql lint` runs `BSQL000`–`BSQL012`. Default text output is `path:line:col: severity[RULE]: message`. `--format json` writes a JSON array. `--format sarif` writes one SARIF 2.1.0 document for every input (stdout, or stderr when `--fix` rewrites stdin). `--fix` applies non-overlapping safe edits (in place for files; fixed SQL on stdout for stdin). `-- noqa` on a line suppresses lint findings that start on that line; `-- noqa: BSQL001, BSQL006` suppresses only those codes. Blanket `-- noqa` does not hide `BSQL000` parse errors unless `BSQL000` is listed.

GitHub Code Scanning:

```yaml
- run: bsql lint --format sarif models/*.sql > bsql.sarif || test $? -eq 1
- uses: github/codeql-action/upload-sarif@v3
  with:
    sarif_file: bsql.sarif
```

`bsql.toml` keys: `dialect`, `max_line_length` (default `100`), `indent_width` (default `4`), `uppercase_keywords` (default `true`), `select_rules`, `exclude_rules`. CLI `--dialect` overrides config. Unknown flags, missing flag values, invalid dialect/format/config, unknown subcommands, IO errors, and non-UTF-8 input exit `2`. Findings exit `1`.

## Development

Requires Blood `v0.0.23` and Clang 16+.

```
blood check
blood lint
blood test
blood build -o bsql
```
