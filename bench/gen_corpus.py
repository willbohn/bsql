#!/usr/bin/env python3
"""Generate deterministic Postgres SQL corpora for bsql benchmarks.

Python 3 stdlib only. The default seed produces the same files on every run.
Clean corpora are written in bsql's canonical layout so `bsql fmt --check` and
`bsql lint` both exit 0. Violation corpora inject controlled BSQL findings.
"""

from __future__ import annotations

import argparse
import hashlib
import random
import shutil
import sys
from pathlib import Path

DEFAULT_SEED = 20260326
SIZES = {
    "small": 10,
    "medium": 100,
    "large": 500,
}

SCHEMAS = ("analytics", "marts", "staging", "core")
FACTS = ("orders", "events", "sessions", "payments", "shipments")
DIMS = ("customers", "products", "regions", "campaigns", "accounts")
STATUSES = ("cancelled", "refunded", "failed", "void")
TIERS = ("gold", "silver", "bronze", "standard")
METRICS = ("amount", "quantity", "revenue", "cost", "discount")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--size",
        choices=("small", "medium", "large", "all"),
        default="all",
        help="corpus size to generate (default: all)",
    )
    parser.add_argument(
        "--out",
        default="bench/corpus",
        help="output directory (default: bench/corpus)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help=f"RNG seed (default: {DEFAULT_SEED})",
    )
    parser.add_argument(
        "--violations",
        action="store_true",
        help="inject controlled lint issues instead of writing a clean corpus",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace the output directory if it already exists",
    )
    return parser.parse_args(argv)


def file_rng(seed: int, size: str, index: int, violations: bool) -> random.Random:
    material = f"{seed}:{size}:{index}:{int(violations)}".encode("ascii")
    digest = hashlib.sha256(material).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def pick(rng: random.Random, items: tuple[str, ...]) -> str:
    return items[rng.randrange(len(items))]


def render_clean(rng: random.Random, index: int) -> str:
    schema = pick(rng, SCHEMAS)
    fact = pick(rng, FACTS)
    dim = pick(rng, DIMS)
    extra = pick(rng, DIMS)
    while extra == dim:
        extra = pick(rng, DIMS)
    metric = pick(rng, METRICS)
    status = pick(rng, STATUSES)
    tier = pick(rng, TIERS)
    cte_count = 2 + (index % 3)
    fact_alias = "f"
    dim_alias = "d"
    extra_alias = "x"
    min_amount = 1 + (index % 9)

    lines: list[str] = [
        f"-- corpus file {index:04d}: {schema}.{fact} joined to {schema}.{dim}",
        "/* multi-CTE rollup with CASE and a window rank */",
        f"WITH {fact}_src AS (",
        "    SELECT",
        f"        {fact_alias}.id,",
        f"        {fact_alias}.{dim}_id,",
        f"        {fact_alias}.{extra}_id,",
        f"        {fact_alias}.{metric},",
        f"        {fact_alias}.created_at",
        f"    FROM {schema}.{fact} AS {fact_alias}",
        f"    WHERE {fact_alias}.status <> '{status}'",
        f"        AND {fact_alias}.created_at >= '2024-01-01'::date",
        f"), {dim}_src AS (",
        "    SELECT",
        f"        {dim_alias}.id,",
        f"        {dim_alias}.region,",
        f"        {dim_alias}.tier",
        f"    FROM {schema}.{dim} AS {dim_alias}",
        f"    WHERE {dim_alias}.tier <> 'inactive'",
    ]

    if cte_count >= 3:
        lines.extend(
            [
                f"), {extra}_src AS (",
                "    SELECT",
                f"        {extra_alias}.id,",
                f"        {extra_alias}.name",
                f"    FROM {schema}.{extra} AS {extra_alias}",
            ]
        )
    if cte_count >= 4:
        lines.extend(
            [
                "), filtered AS (",
                "    SELECT",
                f"        {fact}_src.id,",
                f"        {fact}_src.{dim}_id,",
                f"        {fact}_src.{extra}_id,",
                f"        {fact}_src.{metric},",
                f"        {fact}_src.created_at",
                f"    FROM {fact}_src",
                f"    WHERE {fact}_src.{metric} > 0",
            ]
        )
        fact_cte = "filtered"
    else:
        fact_cte = f"{fact}_src"

    lines.extend(
        [
            ")",
            "SELECT",
            f"    {dim}_src.region,",
            "    CASE",
            f"        WHEN {dim}_src.tier = '{tier}' THEN 'priority'",
            "        ELSE 'standard'",
            "    END AS segment,",
            f"    SUM({fact_cte}.{metric}) AS total_amount,",
            f"    COUNT({fact_cte}.id) AS row_count,",
            f"    ROW_NUMBER() OVER (PARTITION BY {dim}_src.region",
            f"ORDER BY SUM({fact_cte}.{metric}) DESC) AS region_rank",
            f"FROM {fact_cte}",
            f"INNER JOIN {dim}_src ON {fact_cte}.{dim}_id = {dim}_src.id",
        ]
    )
    if cte_count >= 3:
        lines.append(
            f"LEFT JOIN {extra}_src ON {fact_cte}.{extra}_id = {extra}_src.id"
        )
    lines.extend(
        [
            f"WHERE {fact_cte}.{metric} >= {min_amount}",
            f"GROUP BY {dim}_src.region, {dim}_src.tier",
            "ORDER BY total_amount DESC;",
            "",
        ]
    )
    sql = "\n".join(lines)
    too_long = [line for line in sql.splitlines() if len(line) > 100]
    if too_long:
        raise RuntimeError(f"generated line exceeds 100 columns in file {index}: {too_long[0]!r}")
    return sql


def render_violations(clean: str, index: int) -> str:
    lines = clean.splitlines()
    out: list[str] = []
    select_star_done = False
    skipping_select_list = False
    for line in lines:
        stripped = line.lstrip(" ")
        indent = line[: len(line) - len(stripped)]
        if skipping_select_list:
            if stripped.startswith("FROM "):
                skipping_select_list = False
            else:
                continue
        if stripped.startswith("SELECT"):
            if index % 2 == 0 and not select_star_done:
                out.append(f"{indent}select *  ")
                select_star_done = True
                skipping_select_list = True
                continue
            out.append(f"{indent}select{stripped[6:]}  ")
            continue
        if stripped.startswith("FROM "):
            out.append(f"{indent}from {stripped[5:]}")
            continue
        if stripped.startswith("WHERE ") and "<>" in stripped:
            out.append(f"{indent}{stripped.replace('<>', '!=', 1)}")
            continue
        if stripped.startswith("INNER JOIN "):
            out.append(f"{indent}inner join {stripped[11:]}")
            continue
        if stripped.startswith("AND "):
            out.append(f"{indent}and {stripped[4:]}")
            continue
        out.append(line)

    text = "\n".join(out)
    if index % 3 == 0:
        return text
    return text + "\n"


def write_corpus(
    out_dir: Path,
    size: str,
    seed: int,
    violations: bool,
    force: bool,
) -> int:
    count = SIZES[size]
    target = out_dir / (f"{size}-violations" if violations else size)
    if target.exists():
        if not force:
            raise SystemExit(f"{target} already exists (pass --force to replace)")
        shutil.rmtree(target)
    target.mkdir(parents=True)

    width = 3 if count < 1000 else 4
    for index in range(count):
        rng = file_rng(seed, size, index, violations)
        clean = render_clean(rng, index)
        sql = render_violations(clean, index) if violations else clean
        path = target / f"q{index:0{width}d}.sql"
        path.write_text(sql, encoding="utf-8", newline="\n")
    return count


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    out_dir = Path(args.out)
    sizes = list(SIZES) if args.size == "all" else [args.size]
    out_dir.mkdir(parents=True, exist_ok=True)
    for size in sizes:
        n = write_corpus(out_dir, size, args.seed, args.violations, args.force)
        kind = "violations" if args.violations else "clean"
        dest = out_dir / (f"{size}-violations" if args.violations else size)
        print(f"wrote {n} {kind} {size} files to {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
