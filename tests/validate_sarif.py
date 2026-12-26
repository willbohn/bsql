#!/usr/bin/env python3
"""Validate bsql SARIF 2.1.0 output against the vendored OASIS schema."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "tests" / "schemas" / "sarif-schema-2.1.0.json"
SCHEMA_SHA256 = "ad6db49878699b091f3eeb765b6e29e92a34bad4da88664d000c923b549c3a25"

CLEAN_SQL = "SELECT 1;\n"
UTF8_SQL = "SELECT 'café' != 1;\n"
STDIN_SQL = "select 1;\n"

# One file per rule so a single multi-file invocation covers BSQL000–BSQL012.
RULE_SQL = {
    "BSQL000": "SELECT FROM;\n",
    "BSQL001": "select 1;\n",
    "BSQL002": "SELECT 1;  \n",
    "BSQL003": "SELECT 1;",
    "BSQL004": "SELECT\t1;\n",
    "BSQL005": ("SELECT " + ("x" * 120) + ";\n"),
    "BSQL006": "SELECT * FROM t;\n",
    "BSQL007": "SELECT a b FROM t;\n",
    "BSQL008": "SELECT DISTINCT a FROM t GROUP BY a;\n",
    "BSQL009": "SELECT a FROM t ORDER BY 1;\n",
    "BSQL010": "DELETE FROM t;\n",
    "BSQL011": "SELECT 1 WHERE 1 != 2;\n",
    "BSQL012": "SELECT {{ref('x')}};\n",
}


def load_schema() -> dict:
    raw = SCHEMA_PATH.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != SCHEMA_SHA256:
        raise SystemExit(f"SARIF schema SHA-256 mismatch: {digest}")
    schema = json.loads(raw)
    Draft7Validator.check_schema(schema)
    return schema


def run_lint(bsql: str, args: list[str], stdin: str | None = None) -> tuple[int, str]:
    proc = subprocess.run(
        [bsql, "lint", "--format", "sarif", *args],
        input=None if stdin is None else stdin.encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode not in (0, 1):
        raise SystemExit(
            f"bsql lint failed ({proc.returncode}): {proc.stderr.decode('utf-8', 'replace')}"
        )
    return proc.returncode, proc.stdout.decode("utf-8")


def validate(validator: Draft7Validator, label: str, payload: str) -> dict:
    try:
        doc = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{label}: SARIF is not JSON: {exc}") from exc
    errors = sorted(validator.iter_errors(doc), key=lambda e: list(e.path))
    if errors:
        details = "\n".join(f"  {list(err.path)}: {err.message}" for err in errors[:12])
        raise SystemExit(f"{label}: SARIF schema validation failed:\n{details}")
    if doc.get("version") != "2.1.0":
        raise SystemExit(f"{label}: expected SARIF version 2.1.0")
    runs = doc.get("runs")
    if not isinstance(runs, list) or len(runs) != 1:
        raise SystemExit(f"{label}: expected a single SARIF run")
    return doc


def rule_ids(doc: dict) -> set[str]:
    results = doc["runs"][0].get("results") or []
    return {item.get("ruleId") for item in results}


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: validate_sarif.py <bsql-binary>")
    bsql = sys.argv[1]
    schema = load_schema()
    validator = Draft7Validator(schema)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        clean = tmp_path / "clean.sql"
        clean.write_text(CLEAN_SQL, encoding="utf-8")
        code, payload = run_lint(bsql, [str(clean)])
        if code != 0:
            raise SystemExit("clean SQL should exit 0")
        clean_doc = validate(validator, "clean", payload)
        if clean_doc["runs"][0].get("results"):
            raise SystemExit("clean SQL should emit empty SARIF results")

        rule_paths: list[str] = []
        for rule, sql in RULE_SQL.items():
            path = tmp_path / f"{rule}.sql"
            path.write_text(sql, encoding="utf-8")
            rule_paths.append(str(path))
        dbt = tmp_path / "model.sql"
        dbt.write_text("SELECT {{ ref('x') }} FROM t;\n", encoding="utf-8")
        code, payload = run_lint(bsql, rule_paths)
        if code != 1:
            raise SystemExit("violating multi-file SQL should exit 1")
        multi = validate(validator, "multi-file", payload)
        found = rule_ids(multi)
        missing = [rule for rule in RULE_SQL if rule not in found]
        if missing:
            raise SystemExit(f"multi-file SARIF missing rules: {missing}")

        utf8 = tmp_path / "utf8.sql"
        utf8.write_text(UTF8_SQL, encoding="utf-8")
        code, payload = run_lint(bsql, [str(utf8)])
        if code != 1:
            raise SystemExit("UTF-8 SQL should exit 1")
        utf8_doc = validate(validator, "utf8", payload)
        utf8_results = utf8_doc["runs"][0]["results"]
        bang = next(item for item in utf8_results if item.get("ruleId") == "BSQL011")
        region = bang["locations"][0]["physicalLocation"]["region"]
        if region.get("startColumn") != 15:
            raise SystemExit(f"UTF-8 SARIF column mismatch: {region}")

        code, payload = run_lint(bsql, ["-"], stdin=STDIN_SQL)
        if code != 1:
            raise SystemExit("stdin SARIF should exit 1")
        stdin_doc = validate(validator, "stdin", payload)
        uris = {
            item["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
            for item in stdin_doc["runs"][0]["results"]
        }
        if uris != {"stdin"}:
            raise SystemExit(f"stdin SARIF uri mismatch: {uris}")

    print("SARIF 2.1.0 schema validation passed")


if __name__ == "__main__":
    main()
