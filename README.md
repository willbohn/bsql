# bsql

Single-binary SQL formatter and linter written in Blood.

Targets Postgres, SQLite, Snowflake, and BigQuery, including dbt/Jinja repositories. CI output includes SARIF 2.1.0.

## Status

`0.1.0-dev`. This tree includes the CLI skeleton, a lossless SQL lexer, and a fault-tolerant lossless CST parser for Postgres, SQLite, Snowflake, and BigQuery, including dbt/Jinja tags. Formatter and lint rules land in later v0.1 work.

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
- `--check` — exit non-zero when files would change or have findings
- `--fix` — apply safe lint fixes

`lint` and `fmt` parse arguments, load each path (or stdin for `-` / no paths), and run the lossless lexer and CST parser. They still exit `0` after a successful parse; formatter and lint rules are not wired yet. Unknown flags, missing flag values, invalid dialect/format, unknown subcommands, IO errors, and non-UTF-8 input exit `2`. Exit `1` is reserved for lint or format differences.

## Development

Requires Blood `v0.0.23` and Clang 16+.

```
blood check
blood lint
blood test
blood build -o bsql
```
