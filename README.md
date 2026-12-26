# bsql

Single-binary SQL and dbt formatter/linter written in Blood `0.0.23`.

Dialects: Postgres, SQLite, Snowflake, BigQuery. dbt/Jinja tags are preserved. `bsql lint --format sarif` writes SARIF 2.1.0 for GitHub Code Scanning.

## Build

Requires Blood `v0.0.23` and Clang 16+.

```
blood build -o bsql
```

## Usage

```
bsql lint [options] [path...]
bsql fmt  [options] [path...]
bsql --help
bsql --version
```

`-` reads stdin. With no paths, `lint` and `fmt` also read stdin.

| Flag | Meaning |
| --- | --- |
| `--dialect <postgres\|sqlite\|snowflake\|bigquery>` | Override dialect. `bsql fmt` defaults to `postgres`. `bsql lint` defaults to `postgres`, or `dialect` in `bsql.toml` |
| `--format <text\|tty\|diff\|json\|sarif>` | Diagnostic or diff output |
| `--config <path>` | Load `bsql.toml` for `bsql lint` (defaults to `./bsql.toml` when present). `bsql fmt` does not read `bsql.toml` |
| `--check` | `bsql fmt`: exit `1` when files would change; do not rewrite |
| `--diff` | `bsql fmt`: print a unified diff and exit `1` when files would change |
| `--fix` | Apply safe lint fixes |

`bsql fmt` reprints SQL from the lossless CST. Files are rewritten in place only when the formatted text differs. `--diff` prints `--- <path>` / `+++ <path>` hunks. Comments, string literals, quoted identifiers, and dbt/Jinja tags stay intact.

`bsql lint` default text output is `path:line:col: severity[RULE]: message`. `--format json` writes a JSON array. `--format sarif` writes one SARIF 2.1.0 document for every input (stdout, or stderr when `--fix` rewrites stdin). `--fix` applies non-overlapping safe edits.

Exit codes: `0` success, `1` findings or `--check`/`--diff` changes, `2` usage, config, IO, or non-UTF-8 errors.

## Rules

| Code | Fixable | Description |
| --- | --- | --- |
| `BSQL000` | no | SQL parse or lex error |
| `BSQL001` | yes | SQL keywords must be uppercase |
| `BSQL002` | yes | No trailing spaces or tabs at line ends |
| `BSQL003` | yes | Non-empty files must end with a single newline |
| `BSQL004` | yes | No hard tabs outside strings, comments, and Jinja |
| `BSQL005` | no | Lines must not exceed `max_line_length` |
| `BSQL006` | no | Discourage `SELECT *` and `SELECT t.*` |
| `BSQL007` | yes | Require explicit `AS` for SELECT column aliases |
| `BSQL008` | no | `SELECT DISTINCT` is redundant with `GROUP BY` |
| `BSQL009` | no | Avoid positional integers in `ORDER BY` or `GROUP BY` |
| `BSQL010` | no | `DELETE` and `UPDATE` should include `WHERE` |
| `BSQL011` | yes | Prefer `<>` over `!=` |
| `BSQL012` | yes | Require a single space inside dbt/Jinja delimiters |

## Configuration

`bsql.toml`:

```toml
dialect = "postgres"
max_line_length = 100
indent_width = 4
uppercase_keywords = true
select_rules = []
exclude_rules = ["BSQL006"]
```

`bsql.toml` and `--config` apply to `bsql lint`. `bsql fmt` uses `--dialect` (default `postgres`) and a fixed indent of 4 spaces. `indent_width` in `bsql.toml` sets the tab-expansion width for `BSQL004` fixes. CLI `--dialect` overrides config. Empty `select_rules` enables every rule. `exclude_rules` always wins. `BSQL000` stays enabled unless it is listed in `exclude_rules`.

Inline suppression:

```sql
SELECT id FROM t; -- noqa
SELECT id FROM t; -- noqa: BSQL001, BSQL006
```

`-- noqa` on a line suppresses findings that start on that line. `-- noqa: BSQL001, BSQL006` suppresses only those codes. Blanket `-- noqa` does not hide `BSQL000` unless `BSQL000` is listed.

## GitHub Code Scanning

```yaml
- run: bsql lint --format sarif models/*.sql > bsql.sarif || test $? -eq 1
- uses: github/codeql-action/upload-sarif@v3
  with:
    sarif_file: bsql.sarif
```

## Benchmarks

Measured on Linux x86_64, 4 vCPU, Blood `0.0.23`, `hyperfine --warmup 2 --runs 5`. Median wall time:

| Command | 10 files | 100 files | 500 files |
| --- | --- | --- | --- |
| `bsql lint` | 3.6 ms | 19.5 ms | 93.9 ms |
| `bsql fmt --check` | 4.3 ms | 36.7 ms | 180.2 ms |
| `sqruff lint` | 53.2 ms | 248.5 ms | 1.122 s |
| `sqlfluff lint` | 2.554 s | 21.056 s | 106.822 s |

`bsql` v0.1 implements 12 core rules versus `sqlfluff`'s full rule set. Reproduction steps, machine metadata, and min–max ranges are in [`bench/README.md`](bench/README.md).

## Development

```
blood check
blood lint
blood test
blood build -o bsql
```
