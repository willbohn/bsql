#!/usr/bin/env bash
# Reproducible hyperfine harness: bsql vs sqlfluff (and sqruff when present).
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"

export PATH="${HOME}/.local/blood:${HOME}/.local/bin:${PATH}"

CORPUS="$ROOT/bench/corpus"
TMP="$ROOT/bench/tmp"
RESULTS="$ROOT/bench/results"
WARMUP=2
RUNS=5
SQLFLUFF_LARGE_LIMIT_SEC=180

die() {
    echo "bench/run.sh: $*" >&2
    exit 1
}

need() {
    command -v "$1" >/dev/null 2>&1 || die "missing required command: $1"
}

file_count() {
    find "$1" -maxdepth 1 -name '*.sql' | wc -l | tr -d ' '
}

sorted_sql() {
    find "$1" -maxdepth 1 -name '*.sql' | sort
}

capture_status() {
    local out=$1
    shift
    set +e
    "$@" >"$out" 2>&1
    local rc=$?
    set -e
    printf '%s' "$rc"
}

expect_exit() {
    local expect=$1
    local label=$2
    shift 2
    local out="$TMP/preflight-${label}.out"
    local rc
    rc=$(capture_status "$out" "$@")
    if [[ "$rc" != "$expect" ]]; then
        echo "----- $label output -----" >&2
        cat "$out" >&2 || true
        die "$label: expected exit $expect, got $rc"
    fi
    if [[ "$expect" == "1" ]]; then
        [[ -s "$out" ]] || die "$label: exit 1 but diagnostic output was empty"
    fi
    echo "preflight ok: $label exit $rc"
}

cpu_model() {
    if [[ -r /proc/cpuinfo ]]; then
        awk -F ': ' '/model name/ { print $2; exit }' /proc/cpuinfo
    else
        echo "unknown"
    fi
}

ram_total() {
    if [[ -r /proc/meminfo ]]; then
        awk '/MemTotal/ { printf "%.1f GiB", $2 / 1024 / 1024 }' /proc/meminfo
    else
        echo "unknown"
    fi
}

need python3
need hyperfine
need sqlfluff
need blood
need clang

HAVE_SQRUFF=0
if command -v sqruff >/dev/null 2>&1; then
    HAVE_SQRUFF=1
fi

rm -rf "$TMP" "$RESULTS" "$CORPUS"
mkdir -p "$TMP" "$RESULTS" "$CORPUS"

echo "== build =="
BUILD_CMD=(blood build --release -o "$ROOT/bsql")
printf 'build command:'
printf ' %q' "${BUILD_CMD[@]}"
printf '\n'
"${BUILD_CMD[@]}"
[[ -x "$ROOT/bsql" ]] || die "bsql binary missing after build"

echo "== versions =="
{
    echo "bsql: $($ROOT/bsql --version)"
    echo "blood: $(blood --version)"
    echo "sqlfluff: $(sqlfluff --version)"
    echo "hyperfine: $(hyperfine --version)"
    if [[ "$HAVE_SQRUFF" == "1" ]]; then
        echo "sqruff: $(sqruff --version)"
    else
        echo "sqruff: unavailable"
    fi
    echo "python: $(python3 --version)"
    echo "clang: $(clang --version | head -n 1)"
} | tee "$RESULTS/versions.txt"

echo "== machine =="
{
    echo "uname: $(uname -srm)"
    echo "nproc: $(nproc)"
    echo "cpu: $(cpu_model)"
    echo "ram: $(ram_total)"
    echo "uptime: $(uptime)"
    echo "date_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
} | tee "$RESULTS/machine.txt"

echo "== generate corpora =="
python3 "$ROOT/bench/gen_corpus.py" --size all --out "$CORPUS" --force
python3 "$ROOT/bench/gen_corpus.py" --size all --out "$CORPUS" --force --violations

for size in small medium large; do
    clean="$CORPUS/$size"
    viol="$CORPUS/${size}-violations"
    lint_dir="$TMP/lint-$size"
    fmt_dir="$TMP/fmt-$size"
    [[ $(file_count "$clean") -gt 0 ]] || die "no clean files in $clean"
    [[ $(file_count "$viol") -gt 0 ]] || die "no violation files in $viol"

    mapfile -t clean_files < <(sorted_sql "$clean")
    mapfile -t viol_files < <(sorted_sql "$viol")

    echo "== preflight generated $size =="
    expect_exit 0 "bsql-lint-clean-$size" "$ROOT/bsql" lint "${clean_files[@]}"
    expect_exit 0 "bsql-fmt-check-clean-$size" "$ROOT/bsql" fmt --check "${clean_files[@]}"
    expect_exit 1 "bsql-lint-viol-$size" "$ROOT/bsql" lint "${viol_files[@]}"
    expect_exit 1 "sqlfluff-viol-$size" sqlfluff lint --dialect postgres "$viol"
    if [[ "$HAVE_SQRUFF" == "1" ]]; then
        expect_exit 1 "sqruff-viol-$size" sqruff lint "$viol"
    fi

    echo "== prepare lint corpus $size (sqlfluff fix) =="
    rm -rf "$lint_dir" "$fmt_dir"
    cp -a "$clean" "$lint_dir"
    cp -a "$clean" "$fmt_dir"
    sqlfluff fix --dialect postgres "$lint_dir" >/dev/null

    mapfile -t lint_files < <(sorted_sql "$lint_dir")
    mapfile -t fmt_files < <(sorted_sql "$fmt_dir")

    echo "== preflight timed corpora $size =="
    expect_exit 0 "bsql-lint-timed-$size" "$ROOT/bsql" lint "${lint_files[@]}"
    expect_exit 0 "sqlfluff-lint-timed-$size" sqlfluff lint --dialect postgres "$lint_dir"
    if [[ "$HAVE_SQRUFF" == "1" ]]; then
        expect_exit 0 "sqruff-lint-timed-$size" sqruff lint "$lint_dir"
    fi
    expect_exit 0 "bsql-fmt-timed-$size" "$ROOT/bsql" fmt --check "${fmt_files[@]}"
done

run_hyperfine() {
    local name=$1
    shift
    echo "== hyperfine $name =="
    hyperfine --warmup "$WARMUP" --runs "$RUNS" \
        --export-json "$RESULTS/${name}.json" \
        --export-markdown "$RESULTS/${name}.md" \
        "$@"
}

bsql_lint_cmd() {
    local dir=$1
    local cmd="$ROOT/bsql lint"
    local f
    while IFS= read -r f; do
        cmd+=" $(printf '%q' "$f")"
    done < <(sorted_sql "$dir")
    printf '%s' "$cmd"
}

bsql_fmt_cmd() {
    local dir=$1
    local cmd="$ROOT/bsql fmt --check"
    local f
    while IFS= read -r f; do
        cmd+=" $(printf '%q' "$f")"
    done < <(sorted_sql "$dir")
    printf '%s' "$cmd"
}

SQLFLUFF_LARGE=1
echo "== probe sqlfluff large =="
probe_start=$(date +%s)
set +e
sqlfluff lint --dialect postgres "$TMP/lint-large" >/dev/null 2>&1
probe_rc=$?
set -e
probe_end=$(date +%s)
probe_sec=$((probe_end - probe_start))
echo "sqlfluff large probe: exit $probe_rc in ${probe_sec}s"
[[ "$probe_rc" == "0" ]] || die "sqlfluff large probe failed"
if (( probe_sec > SQLFLUFF_LARGE_LIMIT_SEC )); then
    SQLFLUFF_LARGE=0
    echo "sqlfluff large probe exceeded ${SQLFLUFF_LARGE_LIMIT_SEC}s; skipping sqlfluff on large"
fi
echo "$probe_sec" > "$RESULTS/sqlfluff-large-probe-sec.txt"
echo "$SQLFLUFF_LARGE" > "$RESULTS/sqlfluff-large-enabled.txt"

for size in small medium; do
    lint_dir="$TMP/lint-$size"
    fmt_dir="$TMP/fmt-$size"
    hf_args=(
        -n "bsql lint" "$(bsql_lint_cmd "$lint_dir")"
        -n "sqlfluff lint" "sqlfluff lint --dialect postgres $(printf '%q' "$lint_dir")"
    )
    if [[ "$HAVE_SQRUFF" == "1" ]]; then
        hf_args+=(-n "sqruff lint" "sqruff lint $(printf '%q' "$lint_dir")")
    fi
    hf_args+=(
        -n "bsql fmt --check" "$(bsql_fmt_cmd "$fmt_dir")"
    )
    run_hyperfine "lint-fmt-$size" "${hf_args[@]}"
done

large_lint="$TMP/lint-large"
large_fmt="$TMP/fmt-large"
hf_args=(
    -n "bsql lint" "$(bsql_lint_cmd "$large_lint")"
    -n "bsql fmt --check" "$(bsql_fmt_cmd "$large_fmt")"
)
if [[ "$HAVE_SQRUFF" == "1" ]]; then
    hf_args+=(-n "sqruff lint" "sqruff lint $(printf '%q' "$large_lint")")
fi
if [[ "$SQLFLUFF_LARGE" == "1" ]]; then
    hf_args+=(-n "sqlfluff lint" "sqlfluff lint --dialect postgres $(printf '%q' "$large_lint")")
fi
run_hyperfine "lint-fmt-large" "${hf_args[@]}"

python3 "$ROOT/bench/summarize.py"
echo "wrote $RESULTS and $ROOT/bench/README.md"
