#!/usr/bin/env python3
"""Write bench/README.md from hyperfine JSON and harness metadata."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def load_results(name: str) -> list[dict]:
    payload = json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))
    return payload["results"]


def fmt_seconds(value: float) -> str:
    if value < 1:
        return f"{value * 1000:.1f} ms"
    return f"{value:.3f} s"


def row_for(results: list[dict], command_name: str) -> str:
    for item in results:
        if item.get("command_name") == command_name or item.get("command") == command_name:
            median = item["median"]
            lo = item["min"]
            hi = item["max"]
            return f"{fmt_seconds(median)} ({fmt_seconds(lo)}–{fmt_seconds(hi)})"
    return "—"


def command_names(results: list[dict]) -> list[str]:
    names = []
    for item in results:
        names.append(item.get("command_name") or item["command"])
    return names


def markdown_table(sizes: list[tuple[str, list[dict]]]) -> str:
    commands = [
        "bsql lint",
        "sqlfluff lint",
        "sqruff lint",
        "bsql fmt --check",
    ]
    header = "| Command | " + " | ".join(label for label, _ in sizes) + " |"
    sep = "| --- | " + " | ".join("---" for _ in sizes) + " |"
    lines = [header, sep]
    present = set()
    for _, results in sizes:
        present.update(command_names(results))
    for command in commands:
        if command not in present:
            continue
        cells = [row_for(results, command) for _, results in sizes]
        lines.append("| `" + command + "` | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main() -> None:
    versions = read_text(RESULTS / "versions.txt")
    machine = read_text(RESULTS / "machine.txt")
    small = load_results("lint-fmt-small")
    medium = load_results("lint-fmt-medium")
    large = load_results("lint-fmt-large")
    sqlfluff_large = read_text(RESULTS / "sqlfluff-large-enabled.txt") == "1"
    probe_sec = read_text(RESULTS / "sqlfluff-large-probe-sec.txt")

    large_note = (
        f"`sqlfluff` completed a 500-file probe in {probe_sec}s, so the large corpus includes `sqlfluff lint`."
        if sqlfluff_large
        else (
            f"`sqlfluff` needed {probe_sec}s for one 500-file pass, above the harness limit, "
            "so `sqlfluff` was measured on 10 and 100 files only. `bsql` still ran on 500 files."
        )
    )

    table = markdown_table(
        [
            ("small (10 files)", small),
            ("medium (100 files)", medium),
            ("large (500 files)", large),
        ]
    )

    readme = f"""# Benchmarks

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
{machine}

{versions}
```

## Results

Median wall time, with min–max range in parentheses. Lower is faster.

{table}

{large_note}

Timed lint commands run on the `sqlfluff fix` copy of the clean corpus, where every linter exits `0`. Timed `bsql fmt --check` runs on the generated bsql-canonical corpus, where `--check` exits `0`.

## Scope

The corpus files are realistic multi-CTE queries with `SELECT`, `JOIN`, `CASE`, window functions, and comments. They are generated, not taken from a production dbt project. `sqlfluff` startup and its larger rule set dominate its wall time on these sizes.
"""
    (ROOT / "README.md").write_text(readme, encoding="utf-8")
    (RESULTS / "summary.md").write_text(table + "\n", encoding="utf-8")
    print(table)


if __name__ == "__main__":
    main()
