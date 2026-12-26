# Benchmarks

Reproducible `hyperfine` comparison of `bsql` against `sqlfluff` and `sqruff`.

`bsql` v0.1 implements 12 core lint rules (`BSQL001`–`BSQL012`) plus parse errors (`BSQL000`). `sqlfluff` and `sqruff` run their full default rule sets. The timings measure wall-clock lint/format-check throughput on the same files; they are not a rule-for-rule equivalence test.

## Reproduce

Requires Blood `0.0.23`, Clang 16+, Python 3, `hyperfine`, and `sqlfluff`. `sqruff` is optional; the harness includes it when `sqruff` is on `PATH`.

```
python3 -m pip install --user sqlfluff sqruff
# install hyperfine from your package manager or https://github.com/sharkdp/hyperfine
./bench/run.sh
```

`bench/run.sh`:

1. Builds `bsql` with `blood build --release -o bsql`.
2. Generates deterministic corpora with `bench/gen_corpus.py` (seed `20260326`): 10 / 100 / 500 multi-CTE Postgres files.
3. Preflight: `bsql lint` and `bsql fmt --check` exit `0` on the clean generated corpus; `bsql lint`, `sqlfluff lint --dialect postgres`, and `sqruff lint` exit `1` with non-empty diagnostics on the violation corpus.
4. Copies the clean corpus and runs `sqlfluff fix --dialect postgres` so the timed lint corpus exits `0` for `bsql`, `sqlfluff`, and `sqruff`. `--ignore-failure` is not used.
5. Runs `hyperfine --warmup 2 --runs 5` and writes JSON/Markdown under `bench/results/`.

Generated SQL lives in `bench/corpus/` and is not committed.

## Environment

```
uname: Linux 6.12.120+ x86_64
nproc: 4
cpu: Intel(R) Xeon(R) Processor
ram: 15.6 GiB
uptime:  08:11:49 up 3 min,  0 user,  load average: 0.23, 0.20, 0.09
date_utc: 2026-12-26T08:11:49Z

bsql: bsql 0.1.0
blood: blood 0.0.23 (#304e45c1, store vintage #ce5d0f30)
sqlfluff: sqlfluff, version 3.3.1
hyperfine: hyperfine 1.18.0
sqruff: sqruff 0.44.0
python: Python 3.12.3
clang: Ubuntu clang version 18.1.3 (1ubuntu1)
```

## Results

Median wall time, with min–max range in parentheses. Lower is faster.

| Command | small (10 files) | medium (100 files) | large (500 files) |
| --- | --- | --- | --- |
| `bsql lint` | 3.6 ms (2.5 ms–3.8 ms) | 19.5 ms (19.3 ms–20.0 ms) | 93.9 ms (93.3 ms–94.6 ms) |
| `sqlfluff lint` | 2.554 s (2.449 s–2.687 s) | 21.056 s (20.317 s–21.283 s) | 106.822 s (105.412 s–107.390 s) |
| `sqruff lint` | 53.2 ms (52.8 ms–61.8 ms) | 248.5 ms (242.7 ms–252.3 ms) | 1.122 s (1.109 s–1.156 s) |
| `bsql fmt --check` | 4.3 ms (4.2 ms–4.4 ms) | 36.7 ms (36.5 ms–37.0 ms) | 180.2 ms (179.4 ms–181.4 ms) |

`sqlfluff` completed a 500-file probe in 105s, so the large corpus includes `sqlfluff lint`.

Timed lint commands run on the `sqlfluff fix` copy of the clean corpus, where every linter exits `0`. Timed `bsql fmt --check` runs on the generated bsql-canonical corpus, where `--check` exits `0`.

## Scope

The corpus files are realistic multi-CTE queries with `SELECT`, `JOIN`, `CASE`, window functions, and comments. They are generated, not taken from a production dbt project. `sqlfluff` startup and its larger rule set dominate its wall time on these sizes.
